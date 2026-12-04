import numpy as np, cv2, json
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
a=np.array(Image.open('/tmp/w/L_PANEL_RAFA_PLANIMETRIA_copia.png').convert('L'))
b=np.array(Image.open('/tmp/w/L_Tono_saturación_1_copia.png').convert('L'))
D=2
A=cv2.resize(a,(a.shape[1]//D,a.shape[0]//D)); B=cv2.resize(b,(b.shape[1]//D,b.shape[0]//D))
s=cv2.SIFT_create(8000)
ka,da=s.detectAndCompute(A,None); kb,db=s.detectAndCompute(B,None)
m=cv2.BFMatcher().knnMatch(db,da,k=2)
g=[x for x,y in m if x.distance<0.7*y.distance]
pb=np.float32([kb[x.queryIdx].pt for x in g])*D; pa=np.float32([ka[x.trainIdx].pt for x in g])*D
M,inl=cv2.estimateAffine2D(pb,pa,ransacReprojThreshold=6)
print(len(g),inl.sum(),M)
L=json.load(open('/tmp/w/labels.json'))
for l in L:
    bx=l['x']-629; by=l['y']+190+23
    ax,ay=M@[bx,by,1]; l['px']=float(ax); l['py']=float(ay)
    print(l['name'][:30],round(ax),round(ay))
json.dump(L,open('/tmp/w/labels.json','w'),ensure_ascii=False)
