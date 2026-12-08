# Cut the USGS Mars MOLA-HRSC blended DEM (200 m/px, ~296 px/deg, Int16 metres, public domain) into the explorer's
# height layers:
#   mars/data/t64/t64_X_Y.png   whole Mars at 64 px/deg (~926 m), 24 x 12 tiles of 15 x 15 deg, each 960 px plus a 2 px
#                               apron (964 x 964). Each pixel stores the difference from the 16 px/deg grid (t16,
#                               bicubic, exactly as the worker samples it), zigzag-coded in R (high) and G (low byte),
#                               so most of each tile is small numbers and compresses well.
#   mars/data/s256/<site>.png   the six landing-site crops at 256 px/deg (~231 m), same bounds as the 128 px/deg ones,
#                               absolute heights (value + 32768 in R, G), plus mars/data/s256/sites.json.
# The source has the same vertical datum as MOLA (checked: site means agree within tens of metres).
#
# Run:  python -E -P tools/dem/tile_dem.py <Mars_HRSC_MOLA_BlendDEM_Global_200mp_v2.tif> <mars/data> <work folder>
import sys, os, json, time
import numpy as np, tifffile
from PIL import Image

SRC, DATA, WORK = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(WORK, exist_ok=True)
D = tifffile.memmap(SRC)
SH, SW = D.shape
SPPD = SW / 360.0
NODATA = -32768

# ---- 1. resample to 64 px/deg (area average), longitude 0 at x = 0 ----
P = 64; W64, H64 = 360 * P, 180 * P
k = SW / W64                                            # source px per output px (same in y)
f64 = os.path.join(WORK, 'dem64.f32')
if not os.path.exists(f64 + '.ok'):
    out = np.memmap(f64, np.float32, 'w+', shape=(H64, W64))
    t0 = time.time(); B = 64
    for r0 in range(0, H64, B):
        r1 = min(H64, r0 + B)
        y0, y1 = r0 * k, r1 * k
        s0, s1 = int(np.floor(y0)), min(SH, int(np.ceil(y1)) + 1)
        a = D[s0:s1].astype(np.float32)
        bad = a == NODATA
        a[bad] = 0
        img = Image.fromarray(a, 'F').resize((W64, r1 - r0), Image.BOX, box=(0, y0 - s0, SW, min(y1, s1) - s0))
        cnt = Image.fromarray((~bad).astype(np.float32), 'F').resize((W64, r1 - r0), Image.BOX, box=(0, y0 - s0, SW, min(y1, s1) - s0))
        v, c = np.asarray(img), np.asarray(cnt)
        band = np.where(c > 0.5, v / np.maximum(c, 1e-6), np.nan).astype(np.float32)
        out[r0:r1] = np.roll(band, -W64 // 2, axis=1)       # source starts at -180 deg
        if r0 % 1024 == 0: print(f'dem64 rows {r0}/{H64}  {time.time() - t0:.0f}s', flush=True)
    out.flush(); del out
    open(f64 + '.ok', 'w').write('ok')
H = np.memmap(f64, np.float32, 'r', shape=(H64, W64))

# ---- 2. the 16 px/deg grid the worker already has, sampled bicubically (Catmull-Rom) like globalAt() ----
GW, GH = 5760, 2880
G = np.zeros((GH, GW), np.float64)
for ty in range(4):
    for tx in range(8):
        a = np.asarray(Image.open(f'{DATA}/t16/t16_{tx}_{ty}.png').convert('RGBA')).astype(np.int32)
        G[ty * 720:(ty + 1) * 720, tx * 720:(tx + 1) * 720] = a[..., 0] * 256 + a[..., 1] - 32768

def crw(t):
    t2, t3 = t * t, t * t * t
    return [-0.5 * t3 + t2 - 0.5 * t, 1.5 * t3 - 2.5 * t2 + 1, -1.5 * t3 + 2 * t2 + 0.5 * t, 0.5 * t3 - 0.5 * t2]

def base16(rows, cols):
    """t16 bicubic at 64 px/deg pixel centres; rows/cols are 64-grid indices (cols may wrap)."""
    gy = (np.asarray(rows) + 0.5) / 4 - 0.5; gx = (np.asarray(cols) + 0.5) / 4 - 0.5
    fy = np.floor(gy).astype(int); wy = crw(gy - fy)
    tmp = sum(wy[j][:, None] * G[np.clip(fy - 1 + j, 0, GH - 1)] for j in range(4))
    fx = np.floor(gx).astype(int); wx = crw(gx - fx)
    return sum(wx[i][None, :] * tmp[:, (fx - 1 + i) % GW] for i in range(4))

# ---- 3. residual tiles ----
T, A = 15 * P, 2
od = os.path.join(DATA, 't64'); os.makedirs(od, exist_ok=True)
tot, t0 = 0, time.time()
stats = []
for ty in range(12):
    rows = np.arange(ty * T - A, (ty + 1) * T + A)
    rc = np.clip(rows, 0, H64 - 1)
    hband = np.asarray(H[rc[0]:rc[-1] + 1])
    hband = hband[rc - rc[0]]
    for tx in range(24):
        cols = np.arange(tx * T - A, (tx + 1) * T + A)
        h = hband[:, cols % W64]
        b = base16(rows, cols)
        r = np.where(np.isnan(h), 0, np.rint(h - b)).astype(np.int64)
        r = np.clip(r, -32767, 32767)
        z = np.where(r >= 0, 2 * r, -2 * r - 1).astype(np.uint32)
        img = np.zeros(r.shape + (3,), np.uint8)
        img[..., 0] = z >> 8; img[..., 1] = z & 255
        fn = f'{od}/t64_{tx}_{ty}.png'
        Image.fromarray(img, 'RGB').save(fn, compress_level=9)
        tot += os.path.getsize(fn)
        stats.append(float(np.abs(r).mean()))
    print(f't64 row {ty}/12  {tot / 1e6:.1f} MB  {time.time() - t0:.0f}s', flush=True)
print(f't64 total {tot / 1e6:.1f} MB, mean |residual| {np.mean(stats):.1f} m')

# ---- 4. 256 px/deg site crops ----
meta = json.load(open(f'{DATA}/sites.json'))
od = os.path.join(DATA, 's256'); os.makedirs(od, exist_ok=True)
SP = 256; out = {'ppd': SP, 'radius': meta['radius'], 'source': 'USGS MOLA-HRSC blended DEM v2, 200 m', 'sites': {}}
for sid, s in meta['sites'].items():
    rows, cols = s['rows'] * 2, s['cols'] * 2
    lon0 = s['lonLeft'] - 360 if s['lonLeft'] > 180 else s['lonLeft']
    x0, y0 = (lon0 + 180) * SPPD, (90 - s['latTop']) * SPPD
    x1, y1 = x0 + cols / SP * SPPD, y0 + rows / SP * SPPD
    sx0, sy0, sx1, sy1 = int(x0) - 1, int(y0) - 1, int(np.ceil(x1)) + 2, int(np.ceil(y1)) + 2
    a = D[sy0:sy1, sx0:sx1].astype(np.float32)
    nbad = int((a == NODATA).sum())
    if nbad: a[a == NODATA] = np.nan; a = np.where(np.isnan(a), np.nanmean(a), a)
    v = np.asarray(Image.fromarray(a, 'F').resize((cols, rows), Image.BOX, box=(x0 - sx0, y0 - sy0, x1 - sx0, y1 - sy0)))
    u = (np.rint(v).astype(np.int64) + 32768).clip(0, 65535)
    img = np.zeros((rows, cols, 3), np.uint8); img[..., 0] = u >> 8; img[..., 1] = u & 255
    Image.fromarray(img, 'RGB').save(f'{od}/{sid}.png', compress_level=9)
    out['sites'][sid] = {'rows': rows, 'cols': cols, 'latTop': s['latTop'], 'lonLeft': s['lonLeft'], 'lat': s['lat'], 'lon': s['lon'],
                         'min': int(v.min()), 'max': int(v.max())}
    print(f'site {sid}: {cols}x{rows}, nodata {nbad}, {os.path.getsize(f"{od}/{sid}.png") / 1e6:.1f} MB', flush=True)
json.dump(out, open(f'{od}/sites.json', 'w'), indent=1)
print('DONE')
