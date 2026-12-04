import json, numpy as np, cv2
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
out=json.load(open('/tmp/w/flat.json'))
im=np.array(Image.open('/tmp/w/L_PANEL_RAFA_PLANIMETRIA_copia.png').convert('RGB'))
H,W=im.shape[:2]
D=4 # downscale for ECC
def draw(A,layers,shape,th=2):
    c=np.zeros(shape,np.uint8)
    for o in out:
        if o['layer'] in layers and o['kind'] not in('TEXT','MTEXT') and max(p[0] for p in o['pts'])<1100:
            P=np.array(o['pts']); Q=np.c_[P,np.ones(len(P))]@A.T
            if o['closed']: Q=np.r_[Q,Q[:1]]
            cv2.polylines(c,[(Q/D).astype(np.int32)],False,255,th)
    return c
s=6.3; A=np.array([[0,-s,4521],[-s,0,7250]])
gray=cv2.cvtColor(im,cv2.COLOR_RGB2GRAY)
small=cv2.resize(gray,(W//D,H//D),interpolation=cv2.INTER_AREA)
edges=cv2.Canny(small,40,120); edges=cv2.GaussianBlur(edges,(0,0),2).astype(np.float32)
tmpl=draw(A,['A_AGUA','A_FORMA','Propuesta MZ'],small.shape)
tmpl=cv2.GaussianBlur(tmpl,(0,0),2).astype(np.float32)
warp=np.eye(2,3,dtype=np.float32)
cc,warp=cv2.findTransformECC(edges,tmpl,warp,cv2.MOTION_AFFINE,(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,500,1e-6),None,5)
print('cc',cc,warp)
# combine: template point p (small) -> image small: warp maps image->template? findTransformECC(template=edges, input=tmpl): warp maps template coords to input coords
# i.e. input(warp(x)) ~ template(x). input=tmpl(DWG), template=edges(img). so DWGsmall = warp * imgsmall
M=np.r_[warp,[[0,0,1]]]; Minv=np.linalg.inv(M)
A3=np.r_[A,[[0,0,1]]]
S=np.diag([1/D,1/D,1]); Sinv=np.diag([D,D,1])
Afinal=(Sinv@Minv@S@A3)[:2]
print('Afinal',Afinal.tolist())
json.dump(Afinal.tolist(),open('/tmp/w/A_dwg2img.json','w'))
ov=im.copy()//2+64
t=draw(Afinal,['A_AGUA','A_FORMA','Propuesta MZ'],(H//D,W//D),1)
ovs=cv2.resize(ov,(W//D,H//D)); ovs[t>0]=[255,0,0]
Image.fromarray(ovs).save('/tmp/w/overlay.jpg')
