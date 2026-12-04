import json, subprocess, sys, os
res=sys.argv[1]; samples=sys.argv[2]; outdir=sys.argv[3]; only=sys.argv[4:] 
os.makedirs(outdir,exist_ok=True)
P=json.load(open('/tmp/w/gen/points.json'))
w,h=map(int,res.split('x'))
for p in P:
    if only and p['id'] not in only: continue
    out=f"{outdir}/{p['id']}.jpg"
    spec=dict(loc=[p['x'],p['y'],p['eye']],w=w,h=h,samples=int(samples),out=out)
    r=subprocess.run(['python3','/tmp/w/bl/render.py','--',os.environ.get('BLEND','/tmp/w/bl/apyray.blend'),json.dumps(spec)],capture_output=True,text=True)
    print([l for l in r.stdout.splitlines() if 'RENDER' in l] or r.stderr[-500:], flush=True)
