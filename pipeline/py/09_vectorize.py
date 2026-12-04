import numpy as np, cv2, json, random
from scipy import ndimage as ndi
from PIL import Image
S=6.363; UC,VC=2250.0,2240.0
def W(pt): return [round((pt[0]-UC)/S,2), round(-(pt[1]-VC)/S,2)]
def polys(mask, eps=1.2, minarea=40):
    m=mask.astype(np.uint8)
    cnts,hier=cv2.findContours(m,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE)
    out=[]
    if hier is None: return out
    hier=hier[0]
    for i,c in enumerate(cnts):
        if hier[i][3]!=-1: continue
        if cv2.contourArea(c)<minarea: continue
        outer=cv2.approxPolyDP(c,eps,True)[:,0]
        holes=[]; j=hier[i][2]
        while j!=-1:
            h=cnts[j]
            if cv2.contourArea(h)>=minarea: holes.append([W(p) for p in cv2.approxPolyDP(h,eps,True)[:,0]])
            j=hier[j][0]
        if len(outer)>=3: out.append(dict(o=[W(p) for p in outer],h=holes))
    return out
F=np.load('/tmp/w/lab_fill3.npy'); D=np.load('/tmp/w/water_dist.npy'); lab=np.load('/tmp/w/lab_raw.npy')
H,Wd=F.shape
wat=F==4; rib=F==6
# ribbon over water: thin ribbon strips enclosed by water (morphological closing of the water mask, r = 6 m)
k=int(6*S)
wclose=cv2.morphologyEx(wat.astype(np.uint8),cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*k+1,2*k+1))).astype(bool)
land=~(wat|rib)
landd=cv2.dilate(land.astype(np.uint8),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(15,15))).astype(bool)
bridge=rib&wclose&~landd
bridge=cv2.morphologyEx(bridge.astype(np.uint8),cv2.MORPH_OPEN,np.ones((7,7),np.uint8)).astype(bool)
# under the mirador ramp (0_PROYECCION strip over water) -> water
import json as _j
pr=_j.load(open('/tmp/w/gen/proj.json'))
ramp=np.zeros_like(wat,np.uint8)
for g in pr:
    for Q in g:
        Q=np.array(Q)
        if Q[:,0].min()>20 and Q[:,0].max()<82 and Q[:,1].min()>-132 and Q[:,1].max()<-45:
            pts=np.c_[Q[:,0]*S+UC, -Q[:,1]*S+VC].astype(np.int32)
            cv2.fillPoly(ramp,[pts],1)
ramp=cv2.dilate(ramp,np.ones((7,7),np.uint8)).astype(bool)
wat=wat|(ramp&(rib|bridge)); rib=rib&~ramp; bridge=bridge&~ramp
scene={}
scene['street']=polys(F==0)
scene['grass']=polys(F==2)
scene['paving']=polys(F==5)
scene['plaza']=polys(F==10)
scene['ribbon']=polys(rib&~bridge)
scene['bridge']=polys(bridge)
wb=wat|bridge
Db=cv2.distanceTransform(wb.astype(np.uint8),cv2.DIST_L2,5)/S
scene['water']=polys(wb)
scene['depth1']=polys(wb&(Db>=7))
scene['depth2']=polys(wb&(Db>=16))
# bridge height field grid (0.4m)
land=~(wb)
dl=cv2.distanceTransform((~land).astype(np.uint8)|0,cv2.DIST_L2,5)
np.save('/tmp/w/gen/bridge_mask.npy',bridge)
# blocks (lots class 1 region incl lines) -> sidewalk/blocks
blk=(F==1)
scene['block']=polys(blk)
# lots from raw lab: class 1 separated by 8/9 lines; restrict to blk
lots=((lab==1)|(lab==3)|(lab==7))&blk
lots=cv2.morphologyEx(lots.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
# erode block edge 3m (sidewalk)
side=cv2.erode(blk.astype(np.uint8),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*int(3.2*S)+1,)*2))
lots=lots&side
n,cc,st,cen=cv2.connectedComponentsWithStats(lots,connectivity=4)
L=[]
random.seed(7)
for i in range(1,n):
    a=st[i,4]/S/S
    if a<25: continue
    x,y,w,h=st[i,:4]
    sub=(cc[y:y+h,x:x+w]==i).astype(np.uint8)
    cs,_=cv2.findContours(sub,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    c=max(cs,key=cv2.contourArea)+[x,y]
    ap=cv2.approxPolyDP(c,1.5,True)[:,0]
    L.append(dict(o=[W(p) for p in ap],a=round(a,1),c=W(cen[i])))
scene['lots']=L
print({k:len(v) for k,v in scene.items()})
json.dump(scene,open('/tmp/w/gen/ground.json','w'))
import os; print(os.path.getsize('/tmp/w/gen/ground.json')/1e6,'MB')
# parapet polylines: bridge outline segments whose outside neighbour is water
cnts,_=cv2.findContours(bridge.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
wat_only=wat&~bridge
par=[]
for c in cnts:
    if cv2.contourArea(c)<200: continue
    ap=cv2.approxPolyDP(c,1.0,True)[:,0]
    n=len(ap); cur=[]
    M_=cv2.moments(c); 
    for i in range(n):
        a=ap[i]; b=ap[(i+1)%n]; m=(a+b)/2
        # outward probe: test both normals, take the one outside bridge
        d=b-a; L=np.hypot(*d)+1e-9; nrm=np.array([-d[1],d[0]])/L
        ok=False
        for sgn in (1,-1):
            p=(m+sgn*nrm*int(1.2*S)).astype(int)
            if 0<=p[1]<H and 0<=p[0]<Wd and not bridge[p[1],p[0]]:
                ok=bool(wat_only[p[1],p[0]]); break
        if ok:
            if not cur: cur=[W(a)]
            cur.append(W(b))
        else:
            if len(cur)>1: par.append(cur)
            cur=[]
    if len(cur)>1: par.append(cur)
scene['parapets']=par
print('parapets',len(par))
json.dump(scene,open('/tmp/w/gen/ground.json','w'))
