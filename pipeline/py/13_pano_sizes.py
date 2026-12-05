"""v0.5: from each 8K equirect render, write assets/pano/<id>/{8k,4k,2k,1k}.jpg (Lanczos + light sharpening on downscales)."""
import sys, os
from PIL import Image, ImageFilter
src_dir, site = sys.argv[1], sys.argv[2]
only = sys.argv[3:]
for f in sorted(os.listdir(src_dir)):
    if not f.endswith('.jpg'): continue
    pid = f[:-4]
    if only and pid not in only: continue
    im = Image.open(os.path.join(src_dir, f)).convert('RGB')
    out = os.path.join(site, 'assets/pano', pid); os.makedirs(out, exist_ok=True)
    W = im.size[0]
    for name, w, q in (('8k', 8192, 84), ('4k', 4096, 88), ('2k', 2048, 88), ('1k', 1024, 85)):
        if w > W: continue
        r = im if w == W else im.resize((w, w // 2), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=2))
        r.save(os.path.join(out, f'{name}.jpg'), quality=q, optimize=True, progressive=True, subsampling=2)
    print(pid, 'ok', flush=True)
