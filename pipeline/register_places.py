# Referencia: así se ubicaron los lugares de la lámina sobre el GLB (rutas de trabajo locales).
import cv2, numpy as np, json
g = cv2.imread('/tmp/an/o_water.png')[:, :, ::-1].astype(int)
gm = ((g[:,:,0]>200)&(g[:,:,1]<80)&(g[:,:,2]>200)).astype(np.float32)  # 1px/m, X=u-800, Z=v-500
p = cv2.imread('/home/claude/pagina-morfo-2-rafa/assets/plan/planimetria.webp')[:, :, ::-1].astype(int)
# water in plan: light blue-gray
r,gg,b = p[:,:,0],p[:,:,1],p[:,:,2]
pm = ((b>gg-8)&(b>r+12)&(gg>r+5)&(r>120)).astype(np.uint8)
pm = cv2.morphologyEx(pm, cv2.MORPH_OPEN, np.ones((5,5),np.uint8)).astype(np.float32)
cv2.imwrite('/tmp/an/plan_water.png', (pm*255).astype(np.uint8))
T = json.load(open('/home/claude/pagina-morfo-2-rafa/data/project.json'))['plan']['transform']
s, ox, oy = T['scale'], T['ox'], T['oy']
# plan mask -> world (x,y) -> GLB frame guess X=y+a, Z=x+b. Build plan mask in world raster 1px/m: x in [-400,400], y in [-700,400]
# centroid-based initial guess
ys, xs = np.nonzero(pm); wx = (xs-ox)/s; wy = (oy-ys)/s
vs, us = np.nonzero(gm); X = us-800; Z = vs-500
# restrict GLB mask to the park (exclude far stuff)
print('plan centroid x,y', wx.mean(), wy.mean(), 'area m2', len(xs)/s/s)
print('glb centroid X,Z', X.mean(), Z.mean(), 'area', len(us))
a = X.mean()-wy.mean(); b = Z.mean()-wx.mean(); print('a,b', a, b)
# render plan mask into GLB frame with guess, then ECC (euclidean)
H, W = gm.shape
# map GLB pixel (u,v) -> plan px: x = (v-500)-b ; y = (u-800)-a ; px = ox+x*s ; py = oy - y*s
M = np.array([[0, s, ox - (500+b)*s], [-s, 0, oy + (800+a)*s]], np.float32)  # (u,v)->(px,py)
warped = cv2.warpAffine(pm, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
cv2.imwrite('/tmp/an/overlay0.png', np.dstack([warped*255, gm*255, gm*0]).astype(np.uint8))
warp = np.eye(2,3,dtype=np.float32)
cc, warp = cv2.findTransformECC(cv2.GaussianBlur(gm,(0,0),3), cv2.GaussianBlur(warped,(0,0),3), warp, cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT, 500, 1e-6), None, 5)
print('ecc', cc, warp)
w2 = cv2.warpAffine(warped, warp, (W,H), flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
cv2.imwrite('/tmp/an/overlay1.png', np.dstack([w2*255, gm*255, gm*0]).astype(np.uint8))
# final: world(x,y) -> GLB (X,Z): first guess (X,Z)=(y+a, x+b) as pixel (u,v)=(X+800,Z+500) in 'warped' frame; ECC warp maps gm-frame pt to warped-frame pt: q_w = warp @ [u,v,1]
A = np.vstack([warp, [0,0,1]]); Ai = np.linalg.inv(A)
def w2g(x, y):
    u, v = y + a + 800, x + b + 500
    uu, vv, _ = Ai @ np.array([u, v, 1])
    return float(uu-800), float(vv-500)
json.dump({'a':a,'b':b,'warp':warp.tolist()}, open('/home/claude/work/reg.json','w'))
pts = json.load(open('/home/claude/pagina-morfo-2-rafa/data/project.json'))['points']
out = []
for pt in pts:
    X, Z = w2g(pt['x'], pt['y']); out.append({'id':pt['id'],'name':pt['name'],'desc':pt['desc'],'X':round(X,1),'Z':round(Z,1),'heading_old':pt['heading']})
    print(pt['id'], round(X,1), round(Z,1))
json.dump(out, open('/home/claude/work/points_glb.json','w'), ensure_ascii=False, indent=1)
