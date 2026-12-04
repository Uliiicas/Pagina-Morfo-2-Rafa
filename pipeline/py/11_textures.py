import numpy as np, math, random
from PIL import Image, ImageDraw, ImageFilter
random.seed(3)
def leaf_cluster(fn, base_cols, n=900, size=1024, lw=(18,40), elong=2.6, blob=True):
    im=Image.new('RGBA',(size,size),(0,0,0,0)); d=ImageDraw.Draw(im)
    cx=cy=size/2
    for i in range(n):
        # point inside irregular blob
        while True:
            x=random.gauss(0,0.22)*size; y=random.gauss(0,0.22)*size
            if x*x+y*y<(0.45*size)**2: break
        r=math.hypot(x,y)/(0.45*size)
        c=random.choice(base_cols); shade=0.55+0.45*(1-r)*random.uniform(0.6,1.0) if blob else random.uniform(.6,1)
        # top-left lighter
        shade*=1.0+0.25*((-x-y)/(size*0.6))
        col=tuple(int(max(0,min(255,v*shade))) for v in c)+(255,)
        L=random.uniform(*lw); Wd=L/elong; a=random.uniform(0,math.pi)
        pts=[]
        for t in np.linspace(0,2*math.pi,10):
            px=math.cos(t)*L/2; py=math.sin(t)*Wd/2
            pts.append((cx+x+px*math.cos(a)-py*math.sin(a), cy+y+px*math.sin(a)+py*math.cos(a)))
        d.polygon(pts,fill=col)
    im.save(fn)
leaf_cluster('/tmp/w/gen/tex/foliage_green.png',[(85,125,50),(105,145,60),(70,110,42),(125,160,70),(95,130,52)],n=2600,lw=(24,48))
leaf_cluster('/tmp/w/gen/tex/foliage_dark.png',[(55,90,36),(72,110,45),(48,80,32),(90,125,52)],n=2600,lw=(24,48))
leaf_cluster('/tmp/w/gen/tex/foliage_pink.png',[(255,150,185),(255,178,203),(248,128,168),(255,205,220),(252,140,178),(120,140,70)],n=4200,lw=(12,26),elong=1.3)
leaf_cluster('/tmp/w/gen/tex/shrub_tropical.png',[(50,100,40),(70,125,45),(40,85,35),(95,140,55)],n=120,lw=(140,260),elong=3.2)
# flowers for shrubs (heliconia red/orange)
leaf_cluster('/tmp/w/gen/tex/shrub_flower.png',[(50,100,40),(70,125,45),(40,85,35),(220,70,40),(240,120,40)],n=500,lw=(30,70),elong=2.2)
# palm frond: pinnate leaf on 2048x256 (u along rachis)
W,H=2048,384
im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
d.line([(0,H/2),(W,H/2)],fill=(110,95,55,255),width=8)
for i in range(150):
    t=i/150; x=40+t*(W-60)
    L=(H/2-6)*(0.35+0.65*math.sin(math.pi*min(1,t*1.15))) 
    for s in (-1,1):
        ang=math.radians(random.uniform(35,55))
        ex=x+L*math.cos(ang)*0.9; ey=H/2+s*L*math.sin(ang)*1.15
        col=random.choice([(70,110,40),(85,125,45),(60,95,35),(95,135,55)])
        wdt=random.uniform(7,11)
        d.line([(x,H/2),(ex,ey)],fill=col+(255,),width=int(wdt))
im.save('/tmp/w/gen/tex/palm_frond.png')
# grass blades texture
W,H=512,512
im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
for i in range(260):
    x=random.uniform(10,W-10); h=random.uniform(0.4,1.0)*H; bend=random.uniform(-40,40)
    col=random.choice([(80,120,45),(95,135,50),(70,105,40),(110,145,60),(120,140,70)])
    d.line([(x,H),(x+bend*0.5,H-h*0.5),(x+bend,H-h)],fill=col+(255,),width=random.choice([3,4,5]))
im.save('/tmp/w/gen/tex/grass_blades.png')
print('ok')
