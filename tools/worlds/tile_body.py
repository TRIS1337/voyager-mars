# Cut a world's public-domain height and image maps into the explorer's layers (the same layout as Mars and the Moon,
# see tools/moon/tile_moon.py), for the data repository (voyager-data/<body>/).
#
#   heights  any global equirectangular GeoTIFF, left edge 180 W, int16/float (metres above the reference sphere,
#            times --dem-scale). Resampled to 64 px/deg if needed.
#   colour   any global equirectangular 8-bit GeoTIFF, grey (H, W) or RGB (3, H, W) / (H, W, 3), left edge 180 W.
#
# Output (under <out>/<body>/):
#   data/t16/t16_X_Y.png   16 px/deg, 8 x 4 tiles of 720 px (value + 32768 in R high / G low byte)
#   data/t64/t64_X_Y.png   64 px/deg residual over t16 (zigzag), 24 x 12 tiles of 960 + 2 px apron  (only with --t64)
#   data/c64/c64_X_Y.jpg   colour at 64 px/deg, left edge 180 W
#   data/c256/<site>.jpg   colour at 256 px/deg around the sites (only if the colour source is finer than 100 px/deg)
#   textures/8k_<body>.jpg, textures/2k_<body>.jpg   whole globe
#   data/sites.json        radius, sites, colour statistics
#
# Run:  python -E -P tools/worlds/tile_body.py --body mercury --radius 2439400 --dem dem.tif --col mono.tif
#         --out <voyager-data> --work <scratch> [--t64] [--dem-scale 1] [--sites sites.json]
import sys, os, json, time, argparse
import numpy as np, tifffile
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

ap = argparse.ArgumentParser()
ap.add_argument('--body', required=True); ap.add_argument('--radius', type=float, required=True)
ap.add_argument('--dem', required=True); ap.add_argument('--dem-scale', type=float, default=1.0); ap.add_argument('--dem-offset', type=float, default=0.0)
ap.add_argument('--col', required=True); ap.add_argument('--col-stretch', default='')   # 'lo,hi' to stretch DN
ap.add_argument('--out', required=True); ap.add_argument('--work', required=True)
ap.add_argument('--t64', action='store_true'); ap.add_argument('--sea', action='store_true');   # Earth: the sea surface is the ground
ap.add_argument('--sites', default='')
ap.add_argument('--col-gaps', action='store_true', default=None); ap.add_argument('--no-col-gaps', dest='col_gaps', action='store_false')   # 0 = missing (default on)
a = ap.parse_args()
B, R = a.body, a.radius
OUT = os.path.join(a.out, B); DATA = os.path.join(OUT, 'data'); TEX = os.path.join(OUT, 'textures')
for d in (DATA, TEX, a.work): os.makedirs(d, exist_ok=True)
SITES = json.load(open(a.sites, encoding='utf-8')) if a.sites else {}
P = 64; W64, H64 = 360 * P, 180 * P; T, A = 15 * P, 2

def site_box(lat, lon, ppd=256):
    rows = 8 * ppd; cols = min(4096, int(round(rows / max(np.cos(np.radians(lat)), 0.5))))
    w = cols / ppd
    latTop = min(90.0, round((lat + 4) * ppd) / ppd); latTop = max(latTop, -90 + rows / ppd)
    lonLeft = min(360 - w, max(0.0, round((lon - w / 2) * ppd) / ppd))
    return rows, cols, latTop, lonLeft

def area_resample(src, Hout, Wout, band=64, nodata=None, dtype=np.float32, name=''):
    """(H, W) memmap -> (Hout, Wout) float, box-averaged (down) or bilinear (up), ignoring nodata."""
    SH, SW = src.shape; k = SH / Hout; out = np.zeros((Hout, Wout), dtype); t0 = time.time()
    for r0 in range(0, Hout, band):
        r1 = min(Hout, r0 + band); y0, y1 = r0 * k, r1 * k
        s0, s1 = max(0, int(np.floor(y0)) - 1), min(SH, int(np.ceil(y1)) + 1)
        blk = np.asarray(src[s0:s1]).astype(np.float32)
        valid = np.ones_like(blk) if nodata is None else (blk != nodata).astype(np.float32)
        flt = Image.BOX if k > 1 else Image.BILINEAR
        v = np.asarray(Image.fromarray(blk * valid, 'F').resize((Wout, r1 - r0), flt, box=(0, y0 - s0, SW, y1 - s0)))
        c = np.asarray(Image.fromarray(valid, 'F').resize((Wout, r1 - r0), flt, box=(0, y0 - s0, SW, y1 - s0)))
        out[r0:r1] = np.where(c > 0.05, v / np.maximum(c, 1e-6), np.nan)
        if r0 % (band * 32) == 0: print(f'{name} rows {r0}/{Hout}  {time.time() - t0:.0f}s', flush=True)
    return out

def inpaint(h):
    """Fill NaN holes smoothly from their edges (a pull-push pyramid): no invented detail, just a soft blend."""
    bad = np.isnan(h)
    if not bad.any(): return h
    lv = [(np.where(bad, 0, h).astype(np.float32), (~bad).astype(np.float32))]
    while lv[-1][1].min() == 0 and min(lv[-1][0].shape) > 4:
        v, w = lv[-1]; H2, W2 = (v.shape[0] + 1) // 2 * 2, (v.shape[1] + 1) // 2 * 2
        v = np.pad(v, ((0, H2 - v.shape[0]), (0, W2 - v.shape[1])), mode='edge'); w = np.pad(w, ((0, H2 - w.shape[0]), (0, W2 - w.shape[1])), mode='edge')
        lv.append(((v * w).reshape(H2 // 2, 2, W2 // 2, 2).sum((1, 3)), w.reshape(H2 // 2, 2, W2 // 2, 2).sum((1, 3))))
        lv[-1] = (np.where(lv[-1][1] > 0, lv[-1][0] / np.maximum(lv[-1][1], 1e-9), 0), np.minimum(lv[-1][1], 1))
    fill = lv[-1][0]
    for v, w in reversed(lv[:-1]):
        up = np.repeat(np.repeat(fill, 2, 0), 2, 1)[:v.shape[0], :v.shape[1]]
        fill = np.where(w > 0, v, up)
    print(f'inpainted {bad.mean() * 100:.2f} %', flush=True)
    return np.where(bad, fill, h).astype(np.float32)

# ---- 1. heights at 64 px/deg, lon 0 at x = 0 ----
f64 = os.path.join(a.work, f'{B}_dem64.f32')
if not os.path.exists(f64 + '.ok'):
    try: D = tifffile.memmap(a.dem)
    except ValueError: D = tifffile.imread(a.dem)              # compressed (e.g. ETOPO's deflate + float predictor)
    D = D[0] if D.ndim == 3 else D
    nd = -32768 if D.dtype == np.int16 else (-99999 if D.dtype == np.float32 and (D[::97, ::97] == -99999).any() else None)
    h = D.astype(np.float32) if D.shape == (H64, W64) else area_resample(D, H64, W64, nodata=nd, name='dem64')
    if D.shape == (H64, W64) and nd is not None: h = np.where(D == nd, np.nan, h)
    h = h * a.dem_scale + a.dem_offset
    if a.sea: h = np.maximum(h, 0)
    print(f'dem gaps {np.isnan(h).mean() * 100:.3f} %', flush=True); h = inpaint(h)
    out = np.memmap(f64, np.float32, 'w+', shape=(H64, W64)); out[:] = np.roll(h, -W64 // 2, axis=1); out.flush(); del out, h
    open(f64 + '.ok', 'w').write('ok')
H = np.memmap(f64, np.float32, 'r', shape=(H64, W64))
hmin, hmax = float(H[::4, ::4].min()), float(H[::4, ::4].max()); print('height range', hmin, hmax, flush=True)

# ---- 2. t16 ----
GW, GH = 5760, 2880
G = np.asarray(H).reshape(GH, 4, GW, 4).mean((1, 3))
od = os.path.join(DATA, 't16'); os.makedirs(od, exist_ok=True)
Gi = (np.rint(G).astype(np.int64) + 32768).clip(0, 65535)
for ty in range(4):
    for tx in range(8):
        u = Gi[ty * 720:(ty + 1) * 720, tx * 720:(tx + 1) * 720]
        img = np.zeros((720, 720, 3), np.uint8); img[..., 0] = u >> 8; img[..., 1] = u & 255
        Image.fromarray(img, 'RGB').save(f'{od}/t16_{tx}_{ty}.png', compress_level=9)
G = Gi.astype(np.float64) - 32768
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
if a.t64:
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

# ---- 4. colour at 64 px/deg (left edge stays 180 W) ----
C = np.asarray(Image.open(a.col).convert('RGB')) if a.col.lower().endswith(('.jpg', '.jpeg', '.png')) else tifffile.memmap(a.col)
if C.ndim == 3 and C.shape[0] in (3, 4): chans = [C[i] for i in range(3)]
elif C.ndim == 3: chans = [C[..., i] for i in range(3)]
else: chans = [C]
CH, CW = chans[0].shape; cppd = CW / 360.0
lo, hi = [float(x) for x in a.col_stretch.split(',')] if a.col_stretch else (0, 255)
def stretch(v): return np.clip((v - lo) / (hi - lo) * 255, 1, 255) if a.col_stretch else v
NC = len(chans)
f64c = os.path.join(a.work, f'{B}_col64.u8')
if not os.path.exists(f64c + '.ok'):
    out = np.memmap(f64c, np.uint8, 'w+', shape=(H64, W64, NC))
    for i, ch in enumerate(chans):
        v = area_resample(ch, H64, W64, nodata=None if a.col_gaps is False else 0, name=f'col64[{i}]')
        if np.isnan(v).mean() > 0.0005: v = inpaint(v)
        out[..., i] = np.rint(np.where(np.isnan(v), 0, stretch(v))).clip(0, 255).astype(np.uint8)
    out.flush(); del out; open(f64c + '.ok', 'w').write('ok')
C64 = np.memmap(f64c, np.uint8, 'r', shape=(H64, W64, NC))
sm = np.asarray(C64[::8, ::8]).astype(np.float32).mean(2); good = sm > 0
mean_dn = float(sm[good].mean()); print(f'colour mean DN {mean_dn:.1f}, gaps {(1 - good.mean()) * 100:.2f} %', flush=True)
def filled(x):
    x = x.copy(); z = x.max(2) == 0 if x.ndim == 3 else x == 0
    if z.any():
        for i in range(x.shape[2] if x.ndim == 3 else 1):
            c = x[..., i] if x.ndim == 3 else x; n = (c > 0).sum(1)
            rm = np.where(n > 0, c.sum(1) / np.maximum(n, 1), mean_dn); c[z] = np.broadcast_to(rm[:, None], c.shape)[z].astype(np.uint8)
    return x
def to_img(x): x = x[..., 0] if x.ndim == 3 and x.shape[2] == 1 else x; return Image.fromarray(x).convert('RGB')

# ---- 5. 8k and 2k globes ----
g8 = np.zeros((4096, 8192, NC), np.uint8)
for r0 in range(0, 4096, 256):
    y0, y1 = r0 * H64 / 4096, (r0 + 256) * H64 / 4096; s0, s1 = int(y0), min(H64, int(np.ceil(y1)) + 1)
    blk = filled(np.asarray(C64[s0:s1]))
    for i in range(NC): g8[r0:r0 + 256, :, i] = np.asarray(Image.fromarray(blk[..., i]).resize((8192, 256), Image.LANCZOS, box=(0, y0 - s0, W64, y1 - s0)))
to_img(g8).save(os.path.join(TEX, f'8k_{B}.jpg'), quality=86, optimize=True, progressive=True)
to_img(g8).resize((2048, 1024), Image.LANCZOS).save(os.path.join(TEX, f'2k_{B}.jpg'), quality=88, optimize=True)
print(f'8k_{B}.jpg {os.path.getsize(os.path.join(TEX, f"8k_{B}.jpg")) / 1e6:.1f} MB', flush=True); del g8

# ---- 6. c64 tiles ----
od = os.path.join(DATA, 'c64'); os.makedirs(od, exist_ok=True); tot = 0
for ty in range(12):
    band = np.asarray(C64[ty * T:(ty + 1) * T])
    for tx in range(24):
        fn = f'{od}/c64_{tx}_{ty}.jpg'; to_img(filled(band[:, tx * T:(tx + 1) * T])).save(fn, quality=85, optimize=True); tot += os.path.getsize(fn)
    print(f'c64 row {ty}/12  {tot / 1e6:.1f} MB', flush=True)

# ---- 7. c256 site crops, when the source is sharper than c64 ----
if SITES and cppd > 100:
    od = os.path.join(DATA, 'c256'); os.makedirs(od, exist_ok=True); cm = {'ppd': 256, 'sites': {}}
    for sid, (name, lat, lon) in SITES.items():
        rows, cols, latTop, lonLeft = site_box(lat, lon)
        x0 = ((lonLeft + 180) % 360) * cppd; y0 = (90 - latTop) * cppd; x1, y1 = x0 + cols / 256 * cppd, y0 + rows / 256 * cppd
        sx0, sy0, sx1, sy1 = int(x0) - 1, max(0, int(y0) - 1), int(np.ceil(x1)) + 2, min(CH, int(np.ceil(y1)) + 2)
        xs = np.arange(sx0, sx1) % CW
        layers = []
        for ch in chans:
            blk = np.asarray(ch[sy0:sy1])[:, xs]; blk = np.rint(stretch(blk.astype(np.float32))).clip(0, 255).astype(np.uint8)
            if (blk == 0).any(): blk = np.where(blk == 0, np.uint8(max(1, int(mean_dn))), blk)
            layers.append(np.asarray(Image.fromarray(blk).resize((cols, rows), Image.LANCZOS, box=(x0 - sx0, y0 - sy0, x1 - sx0, y1 - sy0))))
        v = np.stack(layers, 2) if NC == 3 else layers[0]
        Image.fromarray(v).convert('RGB').save(f'{od}/{sid}.jpg', quality=85, optimize=True)
        cm['sites'][sid] = {'rows': rows, 'cols': cols, 'latTop': latTop, 'lonLeft': lonLeft}
        print(f'c256 {sid}: {os.path.getsize(f"{od}/{sid}.jpg") / 1e6:.1f} MB', flush=True)
    json.dump(cm, open(f'{od}/sites.json', 'w'), indent=1)
json.dump({'radius': R, 'hmin': hmin, 'hmax': hmax, 'colourMeanDN': mean_dn, 'sites': {k: {'name': v[0], 'lat': v[1], 'lon': v[2]} for k, v in SITES.items()}},
          open(os.path.join(DATA, 'sites.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('DONE')
