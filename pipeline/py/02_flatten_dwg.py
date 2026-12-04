import json, math, sys
def arcpts(cx,cy,r,a0,a1,seg=None):
    while a1<a0: a1+=2*math.pi
    n=max(4,int((a1-a0)/(math.pi/48))) if seg is None else seg
    return [(cx+r*math.cos(a0+(a1-a0)*i/n), cy+r*math.sin(a0+(a1-a0)*i/n)) for i in range(n+1)]
def bulge_seg(p0,p1,b):
    if abs(b)<1e-9: return [p1]
    x0,y0=p0;x1,y1=p1; th=4*math.atan(b); d=math.hypot(x1-x0,y1-y0)
    if d<1e-9: return [p1]
    r=d/(2*math.sin(th/2)); mx,my=(x0+x1)/2,(y0+y1)/2
    h=r*math.cos(th/2); ux,uy=(x1-x0)/d,(y1-y0)/d
    cx,cy=mx-uy*h, my+ux*h
    a0=math.atan2(y0-cy,x0-cx); n=max(3,int(abs(th)/(math.pi/48)))
    return [(cx+abs(r)*math.cos(a0+th*i/n) if r>0 else cx+abs(r)*math.cos(a0+th*i/n), cy+abs(r)*math.sin(a0+th*i/n)) for i in range(1,n+1)]
def flatten(db):
    blocks={b['name']:b for b in db['tables']['BLOCK_RECORD']['entries']}
    out=[]
    def emit(layer,pts,closed,kind,e,T):
        P=[T(x,y) for x,y in pts]
        out.append(dict(layer=layer,pts=P,closed=closed,kind=kind,h=e.get('handle')))
    def walk(ents,T,lay=None):
        for e in ents:
            L=e['layer'] if (lay is None or e['layer']!='0') else lay
            t=e['type']
            if t=='LINE': emit(L,[(e['startPoint']['x'],e['startPoint']['y']),(e['endPoint']['x'],e['endPoint']['y'])],False,t,e,T)
            elif t=='LWPOLYLINE':
                V=e['vertices']; 
                if not V: continue
                closed=bool(e['flag']&1); pts=[(V[0]['x'],V[0]['y'])]
                n=len(V); m=n if closed else n-1
                for i in range(m):
                    a=V[i]; b=V[(i+1)%n]; pts+=bulge_seg((a['x'],a['y']),(b['x'],b['y']),a.get('bulge',0) or 0)
                emit(L,pts,closed,t,e,T)
            elif t=='ARC': emit(L,arcpts(e['center']['x'],e['center']['y'],e['radius'],e['startAngle'],e['endAngle']),False,t,e,T)
            elif t=='CIRCLE': emit(L,arcpts(e['center']['x'],e['center']['y'],e['radius'],0,2*math.pi),True,t,e,T)
            elif t=='INSERT':
                b=blocks.get(e['name']); 
                if not b: continue
                ip=e['insertionPoint']; r=e['rotation']; sx,sy=e['xScale'],e['yScale']; bp=b['basePoint']
                c,s=math.cos(r),math.sin(r)
                def T2(x,y,T=T,ip=ip,c=c,s=s,sx=sx,sy=sy,bp=bp):
                    x=(x-bp['x'])*sx; y=(y-bp['y'])*sy
                    return T(ip['x']+c*x-s*y, ip['y']+s*x+c*y)
                walk(b['entities'],T2,L)
            elif t in('TEXT','MTEXT'):
                p=e.get('startPoint') or e.get('insertionPoint')
                out.append(dict(layer=L,pts=[T(p['x'],p['y'])],kind=t,text=e['text'],closed=False))
            else: print('skip',t,file=sys.stderr)
    walk(db['entities'],lambda x,y:(x,y))
    return out
if __name__=='__main__':
    db=json.load(open('/tmp/w/db.json')); out=flatten(db)
    json.dump(out,open('/tmp/w/flat.json','w'))
    import collections
    bb=collections.defaultdict(lambda:[1e18,1e18,-1e18,-1e18])
    for o in out:
        for x,y in o['pts']:
            b=bb[o['layer']]; b[0]=min(b[0],x);b[1]=min(b[1],y);b[2]=max(b[2],x);b[3]=max(b[3],y)
    for k,v in bb.items(): print(k,[round(a) for a in v])
