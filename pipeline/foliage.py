# Genera una textura de follaje (hojas superpuestas) repetible, propia y libre (CC0), para las copas
# de los árboles del GLB, que no tienen material. Salida: <out>/foliage_{diff,nor,rough}.png (1024 px)
# Uso: python3 pipeline/foliage.py <carpeta_salida>
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFilter
N = 1024; rng = np.random.default_rng(11)
out = sys.argv[1] if len(sys.argv) > 1 else '.'
height = Image.new('F', (N, N), 0.0); col = Image.new('L', (N, N), 40)
hd = ImageDraw.Draw(height); cd = ImageDraw.Draw(col)
def leaf(cx, cy, L, W, ang):
    t = np.linspace(0, np.pi, 14)
    xs = np.concatenate([np.linspace(0, L, 14), np.linspace(L, 0, 14)])
    ys = np.concatenate([np.sin(t) * W, -np.sin(t) * W])
    ca, sa = np.cos(ang), np.sin(ang)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in zip(xs, ys)]
layers = 7
for layer in range(layers):
    for _ in range(1400):
        cx, cy = rng.uniform(0, N, 2); L = rng.uniform(16, 30); W = L * rng.uniform(0.22, 0.34); ang = rng.uniform(0, 2 * np.pi)
        h = (layer + rng.uniform(0, 0.8)) / layers
        lum = int(np.clip(70 + 150 * h + rng.normal(0, 22), 25, 255))
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                if -40 < cx + ox < N + 40 and -40 < cy + oy < N + 40:
                    p = leaf(cx + ox, cy + oy, L, W, ang)
                    hd.polygon(p, fill=h + 0.05); cd.polygon(p, fill=lum)
                    # nervadura central
                    cd.line([p[0], p[13]], fill=max(lum - 30, 0), width=1)
from scipy.ndimage import gaussian_filter
h = gaussian_filter(np.array(height), 1.2, mode="wrap")
gy, gx = np.gradient(np.pad(h, 2, mode='wrap'))[0][2:-2, 2:-2], np.gradient(np.pad(h, 2, mode='wrap'))[1][2:-2, 2:-2]
s = 14.0
n = np.stack([-gx * s, gy * s, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(f'{out}/foliage_nor.png')
c = np.array(col.filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32)
ao = np.clip(0.35 + 0.65 * h / h.max(), 0, 1)
d = np.clip(c * ao, 0, 255).astype(np.uint8)
Image.fromarray(np.stack([d, d, d], -1)).save(f'{out}/foliage_diff.png')
r = np.clip(200 - 60 * h / h.max(), 0, 255).astype(np.uint8)
Image.fromarray(r).save(f'{out}/foliage_rough.png')
