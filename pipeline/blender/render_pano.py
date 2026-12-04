import bpy, sys, json, math, os, time
from mathutils import Vector
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
blend, spec = argv[0], json.loads(argv[1])
bpy.ops.wm.open_mainfile(filepath=blend)
sc=bpy.context.scene
sc.render.resolution_x=spec.get('w',1024); sc.render.resolution_y=spec.get('h',512)
sc.cycles.samples=spec.get('samples',64)
cam=sc.camera
if spec.get('persp'):
    cd=bpy.data.cameras.new('p'); cd.lens=spec.get('lens',24); cd.clip_end=5000
    co=bpy.data.objects.new('p',cd); sc.collection.objects.link(co); sc.camera=co; cam=co
    loc=Vector(spec['loc']); tgt=Vector(spec['target'])
    co.location=loc; co.rotation_euler=(tgt-loc).to_track_quat('-Z','Y').to_euler()
else:
    cam.location=spec['loc']
    cam.rotation_euler=(math.pi/2,0,0)
sc.render.filepath=spec['out']
t=time.time(); bpy.ops.render.render(write_still=True); print('RENDER',spec['out'],round(time.time()-t,1))
