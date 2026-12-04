"""Scatter grass clumps (near viewpoints) and shrub beds (grass edges along water / ribbon) from the classified plan."""
import numpy as np, cv2, json, random
S=6.363; UC,VC=2250,2240
F=np.load('/tmp/w/lab_fill3.npy'); H,W=F.shape
P=json.load(open('/tmp/w/gen/points.json'))
T=json.load(open('/tmp/w/gen/trees.json'))
rng=np.random.default_rng(5)
grass=(F==2)
def w2p(x,y): return x*S+UC, -y*S+VC
# --- grass clumps within R of each viewpoint
clumps=[]
R=22
for p in P:
    n=int(np.pi*R*R*7)
    r=R*np.sqrt(rng.random(n)); a=rng.random(n)*2*np.pi
    xs=p['x']+r*np.cos(a); ys=p['y']+r*np.sin(a)
    u=(xs*S+UC).astype(int); v=(-ys*S+VC).astype(int)
    ok=(u>=0)&(u<W)&(v>=0)&(v<H)
    u,v,xs,ys=u[ok],v[ok],xs[ok],ys[ok]
    g=grass[v,u]
    for x,y in zip(xs[g],ys[g]): clumps.append([round(float(x),2),round(float(y),2)])
# --- shrub beds: grass pixels close (0.5..3.5 m) to water or ribbon
edge_src=np.isin(F,[4,6]).astype(np.uint8)
d=cv2.distanceTransform(1-edge_src,cv2.DIST_L2,5)/S
band=grass&(d>0.6)&(d<3.5)
ys_,xs_=np.where(band)
idx=rng.choice(len(xs_),size=min(len(xs_),int(band.sum()/(S*S)/5.0)),replace=False)  # ~1 shrub / 5 m2 of band
shrubs=[]
for i in idx:
    x=(xs_[i]-UC)/S; y=-(ys_[i]-VC)/S
    shrubs.append([round(float(x),2),round(float(y),2)])
# thin shrubs closer than 1.6 m to each other or under tree trunks
from scipy.spatial import cKDTree
kd=cKDTree(shrubs); keep=np.ones(len(shrubs),bool)
for i,j in sorted(kd.query_pairs(1.6)):
    if keep[i] and keep[j]: keep[j]=False
tk=cKDTree([t['p'] for t in T])
dd,_=tk.query(shrubs); keep&=dd>1.2
shrubs=[s for s,k in zip(shrubs,keep) if k]
json.dump(dict(grass=clumps,shrubs=shrubs),open('/tmp/w/gen/scatter.json','w'))
print('grass clumps',len(clumps),'shrubs',len(shrubs))
