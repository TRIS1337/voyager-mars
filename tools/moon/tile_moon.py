# Cut the Moon's public-domain USGS/NASA maps into the explorer's layers (same layout as Mars, see tools/dem/):
#   heights  LRO LOLA LDEM 118 m (256 px/deg, Int16 x 0.5 m above the 1737.4 km sphere)
#            Lunar_LRO_LOLA_Global_LDEM_118m_Mar2014.tif
#   colour   LRO LROC WAC global morphology mosaic 100 m (~303 px/deg, 8 bit)
#            Lunar_LRO_LROC-WAC_Mosaic_global_100m_June2013.tif
# Output (under <project>/moon/):
#   data/t16/t16_X_Y.png     16 px/deg (~1.9 km), 8 x 4 tiles of 720 px, value + 32768 in R (high) and G (low byte)
#   data/t64/t64_X_Y.png     64 px/deg (~474 m), 24 x 12 tiles of 960 px + 2 px apron, residual over t16 (zigzag)
#   data/s256/<site>.png     the landing sites at the full 256 px/deg (~118 m), absolute heights; data/s256/sites.json
#   data/c64/c64_X_Y.jpg     colour at 64 px/deg, left edge 180 W (as Mars)
#   data/c256/<site>.jpg     colour at 256 px/deg for the sites; data/c256/sites.json
#   textures/8k_moon.jpg     whole Moon, 8192 x 4096, left edge 180 W
#   data/sites.json          site list (name, lat, lon) and the colour statistics the shader uses
#
# Run:  python -E -P tools/moon/tile_moon.py <lola.tif> <wac.tif> <project folder> <work folder>
import sys, os, json, time
import numpy as np, tifffile
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

LOLA, WAC, PROJ, WORK = sys.argv[1:5]
os.makedirs(WORK, exist_ok=True)
OUT = os.path.join(PROJ, 'moon'); DATA = os.path.join(OUT, 'data'); TEX = os.path.join(OUT, 'textures')
for d in (DATA, TEX): os.makedirs(d, exist_ok=True)
R = 1737400.0
SITES = {   # name, lat, east lon (deg)
    'apollo11': ('Apollo 11 · Tranquility Base', 0.674, 23.473),
    'apollo15': ('Apollo 15 · Hadley Rille', 26.132, 3.634),
    'apollo17': ('Apollo 17 · Taurus-Littrow', 20.191, 30.772),
    'tycho': ('Tycho crater', -43.31, 348.64),
    'copernicus': ('Copernicus crater', 9.62, 339.92),
    'change4': ("Chang'e 4 · Von Kármán (far side)", -45.444, 177.588),
}
def site_box(lat, lon, ppd=256):
    rows = 8 * ppd; cols = min(4096, int(round(rows / max(np.cos(np.radians(lat)), 0.5))))
    w = cols / ppd
    latTop = round((lat + 4) * ppd) / ppd
    lonLeft = min(360 - w, max(0.0, round((lon - w / 2) * ppd) / ppd))       # crops never cross 0/360
    return rows, cols, latTop, lonLeft

D = tifffile.memmap(LOLA)                 # (46080, 92160) int16, x 0.5 m
SH, SW = D.shape; assert SW == 92160, D.shape
P = 64; W64, H64 = 360 * P, 180 * P

# ---- 1. heights at 64 px/deg (4 x 4 mean), lon 0 at x = 0 ----
f64 = os.path.join(WORK, 'moon_dem64.f32')
if not os.path.exists(f64 + '.ok'):
    out = np.memmap(f64, np.float32, 'w+', shape=(H64, W64)); t0 = time.time()
    for r0 in range(0, H64, 64):
        a = D[r0 * 4:(r0 + 64) * 4].astype(np.float32) * 0.5
        b = a.reshape(64, 4, W64, 4).mean((1, 3))
        out[r0:r0 + 64] = np.roll(b, -W64 // 2, axis=1)
        if r0 % 1024 == 0: print(f'dem64 rows {r0}/{H64}  {time.time() - t0:.0f}s', flush=True)
    out.flush(); del out; open(f64 + '.ok', 'w').write('ok')
H = np.memmap(f64, np.float32, 'r', shape=(H64, W64))
print('height range', float(np.nanmin(H[::8, ::8])), float(np.nanmax(H[::8, ::8])), flush=True)

# ---- 2. t16 (4 x 4 mean of the 64 grid) ----
GW, GH = 5760, 2880
G = np.asarray(H).reshape(GH, 4, GW, 4).mean((1, 3))
od = os.path.join(DATA, 't16'); os.makedirs(od, exist_ok=True)
Gi = (np.rint(G).astype(np.int64) + 32768).clip(0, 65535)
for ty in range(4):
    for tx in range(8):
        u = Gi[ty * 720:(ty + 1) * 720, tx * 720:(tx + 1) * 720]
        img = np.zeros((720, 720, 3), np.uint8); img[..., 0] = u >> 8; img[..., 1] = u & 255
        Image.fromarray(img, 'RGB').save(f'{od}/t16_{tx}_{ty}.png', compress_level=9)
G = Gi.astype(np.float64) - 32768                 # what the worker will actually read
print('t16 done', flush=True)

def crw(t):
    t2, t3 = t * t, t * t * t
    return [-0.5 * t3 + t2 - 0.5 * t, 1.5 * t3 - 2.5 * t2 + 1, -1.5 * t3 + 2 * t2 + 0.5 * t, 0.5 * t3 - 0.5 * t2]
def base16(rows, cols):
    gy = (np.asarray(rows) + 0.5) / 4 - 0.5; gx = (np.asarray(cols) + 0.5) / 4 - 0.5
    fy = np.floor(gy).astype(int); wy = crw(gy - fy)
    tmp = sum(wy[j][:, None] * G[np.clip(fy - 1 + j, 0, GH - 1)] for j in range(4))
    fx = np.floor(gx).astype(int); wx = crw(gx - fx)
    return sum(wx[i][None, :] * tmp[:, (fx - 1 + i) % GW] for i in range(4))

# ---- 3. t64 residual tiles ----
T, A = 15 * P, 2
od = os.path.join(DATA, 't64'); os.makedirs(od, exist_ok=True); tot, t0, stats = 0, time.time(), []
for ty in range(12):
    rows = np.arange(ty * T - A, (ty + 1) * T + A); rc = np.clip(rows, 0, H64 - 1)
    hband = np.asarray(H[rc[0]:rc[-1] + 1])[rc - rc[0]]
    for tx in range(24):
        cols = np.arange(tx * T - A, (tx + 1) * T + A)
        r = np.clip(np.rint(hband[:, cols % W64] - base16(rows, cols)).astype(np.int64), -32767, 32767)
        z = np.where(r >= 0, 2 * r, -2 * r - 1).astype(np.uint32)
        img = np.zeros(r.shape + (3,), np.uint8); img[..., 0] = z >> 8; img[..., 1] = z & 255
        fn = f'{od}/t64_{tx}_{ty}.png'; Image.fromarray(img, 'RGB').save(fn, compress_level=9)
        tot += os.path.getsize(fn); stats.append(float(np.abs(r).mean()))
    print(f't64 row {ty}/12  {tot / 1e6:.1f} MB  {time.time() - t0:.0f}s', flush=True)
print(f't64 total {tot / 1e6:.1f} MB, mean |residual| {np.mean(stats):.1f} m', flush=True)

# ---- 4. 256 px/deg height crops, straight from the source ----
def src_x(lonE): return ((lonE + 180) % 360) * 256          # source column of an east longitude (left edge 180 W)
od = os.path.join(DATA, 's256'); os.makedirs(od, exist_ok=True)
meta = {'ppd': 256, 'radius': R, 'source': 'LRO LOLA LDEM 118 m (USGS)', 'sites': {}}
for sid, (name, lat, lon) in SITES.items():
    rows, cols, latTop, lonLeft = site_box(lat, lon)
    y0, x0 = int(round((90 - latTop) * 256)), int(round(src_x(lonLeft)))
    xs = (np.arange(cols) + x0) % SW
    v = np.asarray(D[y0:y0 + rows])[:, xs].astype(np.float32) * 0.5
    u = (np.rint(v).astype(np.int64) + 32768).clip(0, 65535)
    img = np.zeros((rows, cols, 3), np.uint8); img[..., 0] = u >> 8; img[..., 1] = u & 255
    Image.fromarray(img, 'RGB').save(f'{od}/{sid}.png', compress_level=9)
    meta['sites'][sid] = {'rows': rows, 'cols': cols, 'latTop': latTop, 'lonLeft': lonLeft, 'lat': lat, 'lon': lon, 'min': int(v.min()), 'max': int(v.max())}
    print(f's256 {sid}: {cols}x{rows}  {v.min():.0f}..{v.max():.0f} m  {os.path.getsize(f"{od}/{sid}.png") / 1e6:.1f} MB', flush=True)
json.dump(meta, open(f'{od}/sites.json', 'w'), indent=1)

# ---- 5. colour at 64 px/deg (area average from ~303 px/deg) ----
C = tifffile.memmap(WAC)                  # (54582, 109164) uint8
CH, CW = C.shape; k = CW / W64
f64c = os.path.join(WORK, 'moon_col64.u8')
if not os.path.exists(f64c + '.ok'):
    out = np.memmap(f64c, np.uint8, 'w+', shape=(H64, W64)); t0 = time.time()
    for r0 in range(0, H64, 64):
        y0, y1 = r0 * k, (r0 + 64) * k; s0, s1 = int(np.floor(y0)), min(CH, int(np.ceil(y1)) + 1)
        a = np.asarray(C[s0:s1]).astype(np.float32)
        valid = (a > 0).astype(np.float32)
        img = Image.fromarray(a * valid, 'F').resize((W64, 64), Image.BOX, box=(0, y0 - s0, CW, min(y1, s1) - s0))
        cnt = Image.fromarray(valid, 'F').resize((W64, 64), Image.BOX, box=(0, y0 - s0, CW, min(y1, s1) - s0))
        v, c = np.asarray(img), np.asarray(cnt)
        out[r0:r0 + 64] = np.rint(np.where(c > 0.05, v / np.maximum(c, 1e-6), 0)).clip(0, 255).astype(np.uint8)   # left edge stays 180 W
        if r0 % 1024 == 0: print(f'col64 rows {r0}/{H64}  {time.time() - t0:.0f}s', flush=True)
    out.flush(); del out; open(f64c + '.ok', 'w').write('ok')
C64 = np.memmap(f64c, np.uint8, 'r', shape=(H64, W64))
sm = np.asarray(C64[::8, ::8]).astype(np.float32); good = sm > 0
mean_dn = float(sm[good].mean()); gaps = 1 - good.mean()
print(f'colour mean DN {mean_dn:.1f}, gaps {gaps * 100:.2f} %', flush=True)
# fill gaps (if any) with the mean of their row, so no black holes
def filled(a):
    a = a.copy(); z = a == 0
    if z.any():
        rm = np.where((a > 0).sum(1) > 0, a.sum(1) / np.maximum((a > 0).sum(1), 1), mean_dn)
        a[z] = np.broadcast_to(rm[:, None], a.shape)[z].astype(np.uint8)
    return a

# ---- 6. 8k global ----
g8 = np.zeros((4096, 8192), np.uint8)
for r0 in range(0, 4096, 256):
    y0, y1 = r0 * H64 / 4096, (r0 + 256) * H64 / 4096; s0, s1 = int(y0), min(H64, int(np.ceil(y1)) + 1)
    a = filled(np.asarray(C64[s0:s1]))
    g8[r0:r0 + 256] = np.asarray(Image.fromarray(a).resize((8192, 256), Image.LANCZOS, box=(0, y0 - s0, W64, y1 - s0)))
Image.fromarray(g8).convert('RGB').save(os.path.join(TEX, '8k_moon.jpg'), quality=86, optimize=True, progressive=True)
Image.fromarray(g8).resize((2048, 1024), Image.LANCZOS).convert('RGB').save(os.path.join(TEX, '2k_moon_wac.jpg'), quality=88, optimize=True)
print(f'8k_moon.jpg {os.path.getsize(os.path.join(TEX, "8k_moon.jpg")) / 1e6:.1f} MB', flush=True)
del g8

# ---- 7. c64 tiles ----
od = os.path.join(DATA, 'c64'); os.makedirs(od, exist_ok=True); tot = 0
for ty in range(12):
    band = np.asarray(C64[ty * T:(ty + 1) * T])
    for tx in range(24):
        fn = f'{od}/c64_{tx}_{ty}.jpg'; Image.fromarray(filled(band[:, tx * T:(tx + 1) * T])).convert('RGB').save(fn, quality=85, optimize=True); tot += os.path.getsize(fn)
    print(f'c64 row {ty}/12  {tot / 1e6:.1f} MB', flush=True)

# ---- 8. c256 site crops (bounds as the height crops), resampled from ~303 px/deg ----
od = os.path.join(DATA, 'c256'); os.makedirs(od, exist_ok=True); cm = {'ppd': 256, 'sites': {}}
cppd = CW / 360.0
for sid, s in meta['sites'].items():
    rows, cols = s['rows'], s['cols']
    x0 = ((s['lonLeft'] + 180) % 360) * cppd; y0 = (90 - s['latTop']) * cppd
    x1, y1 = x0 + cols / 256 * cppd, y0 + rows / 256 * cppd
    sx0, sy0, sx1, sy1 = int(x0) - 1, int(y0) - 1, int(np.ceil(x1)) + 2, int(np.ceil(y1)) + 2
    a = np.asarray(C[sy0:sy1])[:, np.arange(sx0, sx1) % CW]
    v = np.asarray(Image.fromarray(filled(a)).resize((cols, rows), Image.LANCZOS, box=(x0 - sx0, y0 - sy0, x1 - sx0, y1 - sy0)))
    Image.fromarray(v).convert('RGB').save(f'{od}/{sid}.jpg', quality=85, optimize=True)
    cm['sites'][sid] = {'rows': rows, 'cols': cols, 'latTop': s['latTop'], 'lonLeft': s['lonLeft']}
    print(f'c256 {sid}: {os.path.getsize(f"{od}/{sid}.jpg") / 1e6:.1f} MB', flush=True)
json.dump(cm, open(f'{od}/sites.json', 'w'), indent=1)
json.dump({'radius': R, 'colourMeanDN': mean_dn, 'sites': {k: {'name': v[0], 'lat': v[1], 'lon': v[2]} for k, v in SITES.items()}},
          open(os.path.join(DATA, 'sites.json'), 'w'), indent=1, ensure_ascii=False)
print('DONE')
