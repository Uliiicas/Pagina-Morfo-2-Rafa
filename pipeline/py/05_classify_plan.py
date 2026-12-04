import numpy as np, cv2
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
im=np.array(Image.open('/tmp/w/L_PANEL_RAFA_PLANIMETRIA_copia.png').convert('RGB')).astype(np.float32)
H,W=im.shape[:2]
protos=[ # (class, rgb)
 (0,(201,196,176)),(1,(219,218,178)),(1,(213,212,172)),(2,(176,197,141)),(3,(142,166,112)),
 (4,(167,189,182)),(4,(179,200,193)),(4,(197,216,210)),(5,(183,128,83)),(6,(136,71,51)),
 (7,(199,136,154)),(8,(254,254,255)),(8,(241,242,244)),(9,(228,228,218)),(10,(205,170,140))]
cls=np.array([c for c,_ in protos]); P=np.array([p for _,p in protos],np.float32)
lab=np.zeros((H,W),np.uint8)
for y0 in range(0,H,512):
    blk=im[y0:y0+512]
    d=((blk[:,:,None,:]-P[None,None])**2).sum(-1)
    lab[y0:y0+512]=cls[d.argmin(-1)]
# smooth: mode filter via per-class blur
np.save('/tmp/w/lab_raw.npy',lab)
pal=np.array([(120,120,120),(230,220,170),(120,200,90),(30,110,30),(60,140,255),(230,140,60),(140,40,20),(255,80,200),(255,255,255),(200,200,200),(240,190,150)],np.uint8)
Image.fromarray(pal[lab]).resize((W//4,H//4),Image.NEAREST).save('/tmp/w/lab_q.png')
print(np.bincount(lab.ravel(),minlength=11)/lab.size)
