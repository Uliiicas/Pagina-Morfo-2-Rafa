# Máscara de calles (asfalto) vs. césped a partir de un mapa de materiales visto desde arriba
# (pipeline/ground_idmap.cjs lo genera desde el GLB). El GLB usa "Hierba - Marrón" para ambos.
# Calle = parte del suelo conectado más grande, en bandas rectas largas (>130 m) y angostas (<32 m).
# Uso: python3 pipeline/ground_mask.py idmap.png assets/tex/ground_mask.webp
import numpy as np, sys
from PIL import Image, ImageFilter
from scipy import ndimage as nd
im=np.array(Image.open(sys.argv[1]).convert('RGB')).astype(int)
red=(im[...,0]>200)&(im[...,1]<60)&(im[...,2]<60)
res=0.35
lab,n=nd.label(red); sizes=nd.sum(red,lab,range(1,n+1)); big=lab==(np.argmax(sizes)+1)
def runs(m, axis):
    out=np.zeros(m.shape,np.int32)
    a=m if axis==1 else m.T
    o=out if axis==1 else out.T
    for i in range(a.shape[0]):
        row=a[i]; d=np.diff(np.concatenate([[0],row.astype(np.int8),[0]]))
        s=np.where(d==1)[0]; e=np.where(d==-1)[0]
        for a0,b0 in zip(s,e): o[i,a0:b0]=b0-a0
    return out
L=int(130/res)
H=runs(big,1); V=runs(big,0); S=int(32/res)
band=big&(((H>=L)&(V<=S))|((V>=L)&(H<=S)))
k=int(28/res); st=nd.binary_closing(band, structure=np.ones((k,k)), border_value=0)&big
st=st|band
# keep only bands: remove blobs wider than 30 m
dist=nd.distance_transform_edt(st)
print('max half width m',dist.max()*res)
img=Image.fromarray((st*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
img=img.resize((img.width//2, img.height//2), Image.LANCZOS); img.save(sys.argv[2], quality=85)


