import numpy as np, cv2, json
from scipy import ndimage as ndi
from collections import deque
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
out=json.load(open('/tmp/w/flat.json')); A=np.array(json.load(open('/tmp/w/A_dwg2img.json')))
lab=np.load('/tmp/w/lab_raw.npy'); F=np.load('/tmp/w/lab_fill.npy')
H,W=F.shape
# --- plaza vs tree halo (class 10)
m10=(F==10).astype(np.uint8)
n,cc,st,_=cv2.connectedComponentsWithStats(m10)
for i in range(1,n):
    comp=(cc==i).astype(np.uint8)
    cnts,_=cv2.findContours(comp,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    a=st[i,4]; hull=cv2.contourArea(cv2.convexHull(np.vstack(cnts)))
    sol=a/max(hull,1)
    if not(a>3000 and sol>0.8): F[cc==i]=2
    else: print('plaza',st[i],round(sol,2))
# --- water rings from DWG contours
wat=(F==4)
lines=np.zeros((H,W),np.uint8)
for o in out:
    if o['layer']=='A_AGUA' and max(p[0] for p in o['pts'])<1100:
        P=np.array(o['pts']); Q=np.c_[P,np.ones(len(P))]@A.T
        if o['closed']: Q=np.r_[Q,Q[:1]]
        cv2.polylines(lines,[np.round(Q).astype(np.int32)],False,1,3)
reg=wat & (lines==0)
n,cc=cv2.connectedComponents(reg.astype(np.uint8),connectivity=4)
# adjacency graph between components through line pixels; ring index via BFS from components touching land
land=~wat
landd=cv2.dilate(land.astype(np.uint8),np.ones((9,9),np.uint8)).astype(bool)
sizes=np.bincount(cc.ravel())
ring=np.full(n,-1)
q=deque()
for i in np.unique(cc[landd&reg]):
    ring[i]=0; q.append(i)
# neighbors: dilate each comp by 7px across lines
K=np.ones((9,9),np.uint8)
nbr={}
for i in range(1,n):
    if sizes[i]<30: continue
    ys,xs=np.where(cc==i); y0,y1,x0,x1=ys.min(),ys.max(),xs.min(),xs.max()
    sub=cc[max(0,y0-6):y1+7,max(0,x0-6):x1+7]
    d=cv2.dilate((sub==i).astype(np.uint8),K).astype(bool)
    nbr[i]=set(np.unique(sub[d]))-{0,i}
while q:
    i=q.popleft()
    for j in nbr.get(i,()):
        if ring[j]<0 and sizes[j]>=30: ring[j]=ring[i]+1; q.append(j)
R=np.where(cc>0,ring[cc],-1)
R[~wat]=-2
# fill line pixels within water by nearest ring
bad=wat&(R<0)
idx=ndi.distance_transform_edt(bad,return_distances=False,return_indices=True)
R=R[idx[0],idx[1]]; R[~wat]=-2
print('rings',np.unique(R[wat],return_counts=True))
np.save('/tmp/w/water_ring.npy',R.astype(np.int8)); np.save('/tmp/w/lab_fill2.npy',F)
vis=np.zeros((H,W,3),np.uint8); vis[~wat]=(220,220,200)
cols=[(170,210,255),(100,160,240),(40,100,220),(10,50,160),(0,20,90),(0,0,50)]
for r in range(6): vis[R==r]=cols[r]
vis[F==10]=(255,150,100)
Image.fromarray(vis).resize((W//4,H//4)).save('/tmp/w/rings_q.png')
