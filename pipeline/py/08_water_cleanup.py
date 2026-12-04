import numpy as np, cv2
from PIL import Image
S=6.363
F=np.load('/tmp/w/lab_fill2.npy'); R=np.load('/tmp/w/water_ring.npy')
wat=(F==4).astype(np.uint8)
# remove small water specks
n,cc,st,_=cv2.connectedComponentsWithStats(wat)
keep=np.zeros(n,bool); keep[1:]=st[1:,4]>16000
small=(wat>0)&~keep[cc]
from scipy import ndimage as ndi
F2=F.copy(); F2[small]=255
idx=ndi.distance_transform_edt(F2==255,return_distances=False,return_indices=True); F2=F2[idx[0],idx[1]]
wat=(F2==4)
D=cv2.distanceTransform(wat.astype(np.uint8),cv2.DIST_L2,5)/S
for r in (0,1,2):
    m=(R==r)&wat
    if m.any(): print(r, np.percentile(D[m],[5,50,95]).round(1))
np.save('/tmp/w/lab_fill3.npy',F2); np.save('/tmp/w/water_dist.npy',D.astype(np.float32))
