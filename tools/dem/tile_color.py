# Cut the USGS Mars Viking MDIM 2.1 colour mosaic (232 m/px = 256 px/deg, public domain) into the explorer's colour maps:
#   mars/textures/8k_mars.jpg        whole Mars, 8192 x 4096 (left edge 180 W, like 2k_mars.jpg)
#   mars/data/c64/c64_X_Y.jpg        64 px/deg (~926 m), 24 x 12 tiles of 15 x 15 deg (960 px), left edge 180 W
#   mars/data/c256/<site>.jpg        the six landing sites at the full 256 px/deg, same bounds as the height crops
# The colours are matched to 2k_mars.jpg (which the shader is tuned for) with one gain and offset per channel in linear
# light, so the planet keeps its overall look and only gains detail. Gaps in the mosaic are filled from 2k_mars.jpg.
#
# Run:  python -E -P tools/dem/tile_color.py <Mars_Viking_MDIM21_ClrMosaic_global_232m.tif> <project folder> <work folder>
import sys, os, json, time
import numpy as np, tifffile
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

SRC, PROJ, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(WORK, exist_ok=True)
C = tifffile.memmap(SRC)                              # (3, 46080, 92160) uint8, planar
_, SH, SW = C.shape
DATA, TEX = os.path.join(PROJ, 'mars', 'data'), os.path.join(PROJ, 'mars', 'textures')
ref = np.asarray(Image.open(os.path.join(TEX, '2k_mars.jpg')).convert('RGB').resize((4096, 2048), Image.BICUBIC)).astype(np.float32)

def lin(v): v = v / 255.0; return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
def srgb(l): l = np.clip(l, 0, 1); return np.where(l <= 0.0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - 0.055) * 255.0

# ---- 1. 64 px/deg (4x4 box average), as an RGB memmap; mask of gaps ----
P = 64; W64, H64 = 360 * P, 180 * P
f64 = os.path.join(WORK, 'col64.u8')
if not os.path.exists(f64 + '.ok'):
    out = np.memmap(f64, np.uint8, 'w+', shape=(H64, W64, 3))
    t0 = time.time()
    for r0 in range(0, H64, 32):
        a = np.stack([C[c, r0 * 4:(r0 + 32) * 4] for c in range(3)], -1).astype(np.float32)   # (128, SW, 3)
        valid = (a.sum(-1) > 0).astype(np.float32)
        s = (a * valid[..., None]).reshape(32, 4, W64, 4, 3).sum((1, 3)); n = valid.reshape(32, 4, W64, 4).sum((1, 3))
        b = np.where(n[..., None] > 0, s / np.maximum(n, 1)[..., None], 0)
        out[r0:r0 + 32] = np.rint(b).astype(np.uint8)
        if r0 % 1024 == 0: print(f'col64 rows {r0}/{H64}  {time.time() - t0:.0f}s', flush=True)
    out.flush(); del out
    open(f64 + '.ok', 'w').write('ok')
C64 = np.memmap(f64, np.uint8, 'r', shape=(H64, W64, 3))

# ---- 2. colour match to 2k_mars.jpg in linear light (gain + offset per channel, from means and spreads) ----
small = np.asarray(Image.fromarray(np.asarray(C64[::5, ::5])).resize((4096, 2048), Image.BOX)).astype(np.float32)
ok = (small.sum(-1) > 6) & (np.abs(np.linspace(-90, 90, 2048))[:, None] < 70)
ok = np.broadcast_to(ok, small.shape[:2])
LUT = np.zeros((3, 256), np.uint8)
for c in range(3):
    x, y = lin(small[..., c][ok]), lin(ref[..., c][ok])
    g = y.std() / max(x.std(), 1e-6); o = y.mean() - g * x.mean()
    LUT[c] = np.rint(srgb(g * lin(np.arange(256, dtype=np.float32)) + o)).astype(np.uint8)
    print(f'channel {c}: viking mean {x.mean():.4f} sd {x.std():.4f} -> 2k mean {y.mean():.4f} sd {y.std():.4f}  gain {g:.3f} offset {o:+.4f}')
def grade(a):
    out = np.empty_like(a)
    for c in range(3): out[..., c] = LUT[c][a[..., c]]
    gap = a.sum(-1) == 0
    return out, gap
refimg = Image.open(os.path.join(TEX, '2k_mars.jpg')).convert('RGB')
def fill(out, gap, x0, y0, x1, y1):
    """fill gaps from 2k_mars.jpg; (x0..x1, y0..y1) = the block's bounds as fractions of the whole map"""
    if not gap.any(): return out
    h, w = gap.shape
    r = np.asarray(refimg.resize((w, h), Image.BICUBIC, box=(x0 * 2048, y0 * 1024, x1 * 2048, y1 * 1024)))
    out[gap] = r[gap]; return out

# ---- 3. 8k global ----
g8 = np.zeros((4096, 8192, 3), np.uint8)
for r0 in range(0, 4096, 256):
    y0, y1 = r0 * H64 / 4096, (r0 + 256) * H64 / 4096
    s0, s1 = int(y0), min(H64, int(np.ceil(y1)) + 1)
    a, gap = grade(np.asarray(C64[s0:s1]))
    a = fill(a, gap, 0, s0 / H64, 1, s1 / H64)
    g8[r0:r0 + 256] = np.asarray(Image.fromarray(a).resize((8192, 256), Image.LANCZOS, box=(0, y0 - s0, W64, y1 - s0)))
Image.fromarray(g8).save(os.path.join(TEX, '8k_mars.jpg'), quality=86, optimize=True, progressive=True)
print(f'8k_mars.jpg {os.path.getsize(os.path.join(TEX, "8k_mars.jpg")) / 1e6:.1f} MB', flush=True)
del g8

# ---- 4. 64 px/deg tiles ----
T = 15 * P; od = os.path.join(DATA, 'c64'); os.makedirs(od, exist_ok=True); tot = 0
for ty in range(12):
    band = np.asarray(C64[ty * T:(ty + 1) * T])
    for tx in range(24):
        a, gap = grade(band[:, tx * T:(tx + 1) * T])
        a = fill(a, gap, tx / 24, ty / 12, (tx + 1) / 24, (ty + 1) / 12)
        fn = f'{od}/c64_{tx}_{ty}.jpg'; Image.fromarray(a).save(fn, quality=85, optimize=True); tot += os.path.getsize(fn)
    print(f'c64 row {ty}/12  {tot / 1e6:.1f} MB', flush=True)

# ---- 5. 256 px/deg site crops (bounds from the height crops) ----
meta = json.load(open(os.path.join(DATA, 'sites.json')))
od = os.path.join(DATA, 'c256'); os.makedirs(od, exist_ok=True); out = {'ppd': 256, 'sites': {}}
for sid, s in meta['sites'].items():
    rows, cols = s['rows'] * 2, s['cols'] * 2
    lon0 = s['lonLeft'] - 360 if s['lonLeft'] > 180 else s['lonLeft']
    x0, y0 = int(round((lon0 + 180) * 256)), int(round((90 - s['latTop']) * 256))
    a = np.stack([C[c, y0:y0 + rows, x0:x0 + cols] for c in range(3)], -1)
    a, gap = grade(a)
    a = fill(a, gap, x0 / SW, y0 / SH, (x0 + cols) / SW, (y0 + rows) / SH)
    Image.fromarray(a).save(f'{od}/{sid}.jpg', quality=85, optimize=True)
    out['sites'][sid] = {'rows': rows, 'cols': cols, 'latTop': s['latTop'], 'lonLeft': s['lonLeft']}
    print(f'c256 {sid}: {cols}x{rows}, gaps {int(gap.sum())}, {os.path.getsize(f"{od}/{sid}.jpg") / 1e6:.1f} MB', flush=True)
json.dump(out, open(os.path.join(od, 'sites.json'), 'w'), indent=1)
print('DONE')
