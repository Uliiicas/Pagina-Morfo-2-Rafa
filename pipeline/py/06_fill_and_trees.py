import numpy as np, cv2, json
from scipy import ndimage as ndi
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
S=6.363; UC,VC=2250.0,2240.0
def w(u,v): return [round((u-UC)/S,3), round(-(v-VC)/S,3)]
im=np.array(Image.open('/tmp/w/L_PANEL_RAFA_PLANIMETRIA_copia.png').convert('RGB')).astype(np.float32)
lab=np.load('/tmp/w/lab_raw.npy')
H,W=lab.shape
# mode filter 5x5 for specks (exclude lines)
def mode_filter(l, k=5, classes=range(11)):
    best=np.zeros(l.shape,np.float32); out=l.copy()
    for c in classes:
        f=cv2.blur((l==c).astype(np.float32),(k,k))
        m=f>best; out[m]=c; best[m]=f[m]
    return out
# trees
pink=(lab==7); dgreen=(lab==3)
# fill lines(8), light(9), trees(3,7) by nearest other label
base=lab.copy()
mask=np.isin(base,[8,9,3,7])
idx=ndi.distance_transform_edt(mask,return_distances=False,return_indices=True)
filled=base[idx[0],idx[1]]
filled=mode_filter(filled,7)
np.save('/tmp/w/lab_fill.npy',filled)
# lot separation lines: keep 8/9 lines inside lot regions
# water depth subclass
wat=(filled==4)
shades=np.array([(197,216,210),(179,200,193),(167,189,182)],np.float32)
d=((im[:,:,None,:]-shades[None,None])**2).sum(-1); ws=d.argmin(-1).astype(np.uint8)
ws[~wat]=255
m2=wat & np.isin(lab,[8,9,3,7,10,5,6,0,1,2])  # non-water-colored pixels inside water (lines, shadows)
ws[m2]=255
idx=ndi.distance_transform_edt(ws==255,return_distances=False,return_indices=True)
ws=ws[idx[0],idx[1]]; ws[~wat]=255
ws2=ws.copy()
for _ in range(2): ws2=mode_filter(np.where(wat,ws2,9).astype(np.uint8),9,range(3)); ws2[~wat]=255
np.save('/tmp/w/water_sub.npy',ws2)
pal=np.array([(120,120,120),(230,220,170),(120,200,90),(30,110,30),(60,140,255),(230,140,60),(140,40,20),(255,80,200),(255,255,255),(200,200,200),(240,190,150)],np.uint8)
vis=pal[filled].copy(); wp=np.array([(150,200,255),(80,150,240),(20,80,200)],np.uint8)
vis[wat]=wp[np.clip(ws2[wat],0,2)]
Image.fromarray(vis).resize((W//4,H//4),Image.NEAREST).save('/tmp/w/fill_q.png')
# tree detection: blobs on pink / dgreen masks (original) 
trees=[]
for kind,m in (('lapacho',pink),('arbol',dgreen)):
    m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    dt=cv2.distanceTransform(m,cv2.DIST_L2,5)
    # local maxima of dt with radius >= 6px (~1m)
    mx=ndi.maximum_filter(dt,size=31)
    pk=np.argwhere((dt==mx)&(dt>=8))
    # non-max suppression
    pk=sorted(pk.tolist(),key=lambda p:-dt[p[0],p[1]])
    kept=[]
    for y,x in pk:
        r=dt[y,x]
        if all((y-a)**2+(x-b)**2>(0.9*max(r,rr))**2 for a,b,rr in kept): kept.append((y,x,r))
    for y,x,r in kept: trees.append(dict(kind=kind,p=w(x,y),r=round(float(r)/S,2),under=int(filled[y,x])))
print(len(trees), sum(t['kind']=='lapacho' for t in trees))
json.dump(trees,open('/tmp/w/gen/trees.json','w'))
