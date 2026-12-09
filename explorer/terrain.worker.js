// Terrain worker for the Mars explorer.
// Builds one quadtree chunk of the planet at a time: a (N+1)x(N+1) grid on a cube-sphere face, with
// elevation from NASA MOLA (16 px/deg everywhere) refined by the USGS MOLA-HRSC blended DEM (64 px/deg everywhere,
// 256 px/deg at the six landing sites; 128 px/deg MOLA crops if those files are missing) and, below the
// resolution of the data, seeded procedural detail (gentle rolling relief, sand ripples). No craters are invented:
// the ones you see are the real ones in the data. The detail is a pure function of the 3D position on Mars, so the
// same place always gets exactly the same rocks and nothing has to be stored.
// The same code builds the Moon (B4/C1): 'init' names the body's data folder and radius; grids are scaled by metres per
// degree, so the layers switch in at the same vertex spacing relative to their own pixel size.
'use strict';
const D2R = Math.PI / 180;
let R = 3396000;                 // the body's datum radius (m): Mars (MOLA) by default, the Moon 1737400
let MPD = R * D2R, KS = 1;       // metres per degree of latitude; KS = scale of this body's grids against Mars'
let RIPPLES = true;              // wind ripples in sand (Mars only)
const N = 32;                    // grid cells per chunk side

// ---- cube-sphere faces: normal n, axes a, b (keep identical to index.html) ----
const FACES = [
  [[1, 0, 0], [0, 0, -1], [0, 1, 0]], [[-1, 0, 0], [0, 0, 1], [0, 1, 0]],
  [[0, 1, 0], [1, 0, 0], [0, 0, -1]], [[0, -1, 0], [1, 0, 0], [0, 0, 1]],
  [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [-1, 0, 0], [0, 1, 0]],
];
function cubeDir(f, u, v, out){
  const [n, a, b] = FACES[f], tu = Math.tan(u * Math.PI / 4), tv = Math.tan(v * Math.PI / 4);
  const x = n[0] + tu * a[0] + tv * b[0], y = n[1] + tu * a[1] + tv * b[1], z = n[2] + tu * a[2] + tv * b[2];
  const l = Math.hypot(x, y, z); out[0] = x / l; out[1] = y / l; out[2] = z / l; return out;
}

// ---- MOLA data ----
let G = null, GW = 5760, GH = 2880;          // global 16 px/deg grid (Int16, metres)
const SITES = [];                            // 128 px/deg crops
async function decodePng(url){
  const r = await fetch(url); if (!r.ok) throw new Error(url + ' ' + r.status);
  const bmp = await createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  const c = new OffscreenCanvas(bmp.width, bmp.height), cx = c.getContext('2d', { willReadFrequently: true });
  cx.drawImage(bmp, 0, 0); const d = cx.getImageData(0, 0, bmp.width, bmp.height).data, a = new Int16Array(bmp.width * bmp.height);
  for (let i = 0; i < a.length; i++) a[i] = d[i * 4] * 256 + d[i * 4 + 1] - 32768;
  return { a, w: bmp.width, h: bmp.height };
}
async function load(base){
  G = new Int16Array(GW * GH); SITES.length = 0; T64.clear(); T64_OK = false; SITE_LAZY = false;
  const jobs = [];
  for (let ty = 0; ty < 4; ty++) for (let tx = 0; tx < 8; tx++) jobs.push(decodePng(`${base}t16/t16_${tx}_${ty}.png`).then(t => {
    for (let y = 0; y < 720; y++) G.set(t.a.subarray(y * 720, y * 720 + 720), (ty * 720 + y) * GW + tx * 720);
  }));
  await Promise.all(jobs);
  BASE = base;
  // landing-site crops: 256 px/deg (USGS MOLA-HRSC blend) if present, else the 128 px/deg MOLA ones loaded now
  const m2 = await fetch(base + 's256/sites.json').then(r => r.ok ? r.json() : null).catch(() => null);
  if (m2){ for (const [id, s] of Object.entries(m2.sites)) SITES.push({ id, a: null, w: s.cols, h: s.rows, latTop: s.latTop, lonLeft: s.lonLeft, ppd: m2.ppd, url: `${base}s256/${id}.png` }); SITE_LAZY = true; }
  else if (R === 3396000){                                   // (Mars only: the older 128 px/deg MOLA crops)
    const meta = await (await fetch(base + 'sites.json')).json();
    await Promise.all(Object.entries(meta.sites).map(async ([id, s]) => {
      const t = await decodePng(`${base}${id}.png`);
      SITES.push({ id, a: t.a, w: t.w, h: t.h, latTop: s.latTop, lonLeft: s.lonLeft, ppd: meta.ppd });
    }));
  }
  T64_OK = await fetch(base + 't64/t64_0_0.png').then(r => r.ok).catch(() => false);
}
// ---- finer data, loaded when a request needs it ----
// Which data a height uses depends only on the vertex spacing s, never on what happens to be loaded, so a chunk and the
// parent shape it morphs toward (heights at 2s, 4s) always agree: 16 px/deg for coarse chunks, the 64 px/deg layer
// (USGS MOLA-HRSC blend, ~926 m) from s < 4 km, the 256 px/deg site crops (~231 m) from s < 1 km.
let BASE = '', T64_OK = false, SITE_LAZY = false;
const T64 = new Map(), T64_TILE = 960, T64_A = 2, T64_W = T64_TILE + 2 * T64_A, T64_MAX = 48;
const w64 = s0 => { const s = s0 / KS; return s <= 2000 ? 1 : s >= 4000 ? 0 : (t => t * t * (3 - 2 * t))((4000 - s) / 2000); };
const wSite = s0 => { const s = s0 / KS; return s <= 500 ? 1 : s >= 1000 ? 0 : (t => t * t * (3 - 2 * t))((1000 - s) / 500); };
const t64key = (lat, lon) => { const tx = Math.min(23, Math.floor(lon * 64 / T64_TILE)), ty = Math.max(0, Math.min(11, Math.floor((90 - lat) * 64 / T64_TILE))); return ty * 24 + tx; };
async function loadT64(key){
  let t = T64.get(key);
  if (!t){
    t = { a: null, p: decodePng(`${BASE}t64/t64_${key % 24}_${(key / 24) | 0}.png`).then(r => {
      const a = new Int16Array(r.a.length);                   // zigzag residual over the 16 px/deg grid
      for (let i = 0; i < a.length; i++){ const z = r.a[i] + 32768; a[i] = z & 1 ? -((z + 1) >> 1) : z >> 1; }
      t.a = a; }).catch(() => { t.a = new Int16Array(T64_W * T64_W); }) };   // missing tile: no correction
    T64.set(key, t);
    if (T64.size > T64_MAX){ for (const [k, v] of T64){ if (v.a && k !== key){ T64.delete(k); break; } } }
  } else { T64.delete(key); T64.set(key, t); }                 // most recently used last
  if (!t.a) await t.p;
}
async function loadSite(S){ if (!S.a){ if (!S.p) S.p = decodePng(S.url).then(r => { S.a = r.a; }).catch(() => { S.bad = true; }); await S.p; } }
const inSite = (S, lat, lon) => lat <= S.latTop && lat >= S.latTop - S.h / S.ppd && lon >= S.lonLeft && lon <= S.lonLeft + S.w / S.ppd;
// make sure every tile/crop the points need at spacing s is in memory
async function need(points, s){
  if ((s >= 4000 * KS || !T64_OK) && (s >= 1000 * KS || !SITE_LAZY)) return;
  const keys = new Set(), sites = new Set();
  for (const [lat, lon] of points){
    if (T64_OK && s < 4000 * KS){
      if (Math.abs(lat) > 86){ const ty = lat > 0 ? 0 : 11; for (let tx = 0; tx < 24; tx++) keys.add(ty * 24 + tx); }
      else keys.add(t64key(lat, lon));
    }
    if (SITE_LAZY && s < 1000 * KS) for (const S of SITES) if (!S.a && !S.bad && inSite(S, lat, lon)) sites.add(S);
  }
  await Promise.all([...[...keys].map(loadT64), ...[...sites].map(loadSite)]);
}
const latLon = d => { const lat = Math.asin(Math.max(-1, Math.min(1, d[1]))) / D2R; let lon = Math.atan2(-d[2], d[0]) / D2R; if (lon < 0) lon += 360; return [lat, lon]; };
function chunkPoints(face, u0, v0, size, pad){
  const pts = [], d = [0, 0, 0], n = 8;
  for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++){ cubeDir(face, u0 - pad + (size + 2 * pad) * i / n, v0 - pad + (size + 2 * pad) * j / n, d); pts.push(latLon(d)); }
  return pts;
}
const crw = t => { const t2 = t * t, t3 = t2 * t; return [-0.5 * t3 + t2 - 0.5 * t, 1.5 * t3 - 2.5 * t2 + 1, -1.5 * t3 + 2 * t2 + 0.5 * t, 0.5 * t3 - 0.5 * t2]; };
function globalAt(x, y){ // x, y in pixels (centres at +0.5); bicubic, wraps in longitude
  const fx = Math.floor(x), fy = Math.floor(y), wx = crw(x - fx), wy = crw(y - fy); let s = 0;
  for (let j = 0; j < 4; j++){ const yy = Math.min(GH - 1, Math.max(0, fy - 1 + j)), row = yy * GW; let r = 0;
    for (let i = 0; i < 4; i++){ let xx = (fx - 1 + i) % GW; if (xx < 0) xx += GW; r += wx[i] * G[row + xx]; }
    s += wy[j] * r; }
  return s;
}
function cropAt(S, x, y){
  const fx = Math.floor(x), fy = Math.floor(y), wx = crw(x - fx), wy = crw(y - fy); let s = 0;
  for (let j = 0; j < 4; j++){ const yy = Math.min(S.h - 1, Math.max(0, fy - 1 + j)), row = yy * S.w; let r = 0;
    for (let i = 0; i < 4; i++){ const xx = Math.min(S.w - 1, Math.max(0, fx - 1 + i)); r += wx[i] * S.a[row + xx]; }
    s += wy[j] * r; }
  return s;
}
// elevation from the measured data; returns [height, resolution of the data there in metres]
function molaH(lat, lon, s){
  let h = globalAt(lon * 16 - 0.5, (90 - lat) * 16 - 0.5), res = MPD / 16;
  const k64 = T64_OK ? w64(s) : 0;
  if (k64 > 0){
    const key = t64key(lat, lon), t = T64.get(key);
    if (t && t.a){
      const x = lon * 64 - 0.5 - ((key % 24) * T64_TILE - T64_A), y = (90 - lat) * 64 - 0.5 - (((key / 24) | 0) * T64_TILE - T64_A);
      h += k64 * cropAt({ a: t.a, w: T64_W, h: T64_W }, x, y); res = MPD / 16 + (MPD / 64 - MPD / 16) * k64;
    }
  }
  const kS = SITE_LAZY ? wSite(s) : 1;
  if (kS > 0) for (const S of SITES){
    if (!S.a) continue;
    const x = (lon - S.lonLeft) * S.ppd - 0.5, y = (S.latTop - lat) * S.ppd - 0.5;
    const e = Math.min(x, y, S.w - 1 - x, S.h - 1 - y), M = 0.47 * S.ppd; if (e <= 2) continue;
    const w = e >= M ? 1 : (e - 2) / (M - 2), ws = w * w * (3 - 2 * w) * kS, rs = MPD / S.ppd;   // metres per pixel (1 deg = 59.27 km on Mars, 30.32 km on the Moon)
    h += (cropAt(S, x, y) - h) * ws; res += (rs - res) * ws;
  }
  return [h, res];
}

// ---- seeded procedural detail, a pure function of the 3D point (metres) ----
function hsh(x, y, z, s){
  let h = Math.imul(x | 0, 0x8da6b343) ^ Math.imul(y | 0, 0xd8163841) ^ Math.imul(z | 0, 0xcb1ab31f) ^ Math.imul(s, 0x27d4eb2d);
  h ^= h >>> 13; h = Math.imul(h, 0x5bd1e995); h ^= h >>> 15; return h >>> 0;
}
const h01 = (x, y, z, s) => (hsh(x, y, z, s) & 0xffffff) / 16777216;
function vnoise3(x, y, z, s){
  const ix = Math.floor(x), iy = Math.floor(y), iz = Math.floor(z), fx = x - ix, fy = y - iy, fz = z - iz;
  const q = t => t * t * t * (t * (t * 6 - 15) + 10), ux = q(fx), uy = q(fy), uz = q(fz);
  const l = (a, b, t) => a + (b - a) * t;
  const c = (i, j, k) => h01(ix + i, iy + j, iz + k, s);
  return l(l(l(c(0, 0, 0), c(1, 0, 0), ux), l(c(0, 1, 0), c(1, 1, 0), ux), uy), l(l(c(0, 0, 1), c(1, 0, 1), ux), l(c(0, 1, 1), c(1, 1, 1), ux), uy), uz) - 0.5;
}
// relief below the data: octaves from about the data spacing down to the vertex spacing s
function detail(px, py, pz, s, res){
  const rough = 0.45 + 1.1 * Math.min(1, Math.max(0, (vnoise3(px / 23000, py / 23000, pz / 23000, 7) + 0.3) / 0.6));
  let h = 0, lam = 2048;
  while (lam > 2 * res) lam *= 0.5;            // only what the data does not already contain
  for (let k = 0; k < 14 && lam >= 1.5 * s; k++, lam *= 0.5){
    const w = Math.min(1, (lam - 1.5 * s) / (1.5 * s));
    h += w * rough * 0.22 * Math.pow(lam, 0.8) * vnoise3(px / lam + k * 17.31, py / lam - k * 7.7, pz / lam + k * 3.1, 11 + k);
  }
  return h;
}
// (no invented craters: every crater you see is in the MOLA data)
function ripples(px, py, pz, s, field){
  if (s > 1.2 || !RIPPLES) return 0;
  const sand = vnoise3(px / 240, py / 240, pz / 240, 21) + 0.5 * vnoise3(px / 97, py / 97, pz / 97, 26);
  const k = Math.max(field, Math.min(1, Math.max(0, (sand - 0.05) / 0.3))); if (k <= 0) return 0;
  const ph = (px * 0.8 + pz * 0.6 + py * 0.3) * (6.2831853 / 5.5) + 3 * vnoise3(px / 31, py / 31, pz / 31, 8);
  return k * Math.min(1, (1.2 - s) / 0.6) * 0.09 * (Math.pow(0.5 + 0.5 * Math.sin(ph), 1.6) - 0.4);
}
// dune fields: dark basaltic sand gathered in low ground (northern plains, crater and canyon floors), 0..1
function duneField(px, py, pz, h0){
  // fewer, larger fields (tens of km), not a leopard pattern
  const n = vnoise3(px / 60000, py / 60000, pz / 60000, 61) + 0.45 * vnoise3(px / 18000, py / 18000, pz / 18000, 62);
  const low = Math.min(1, Math.max(0, (1000 - h0) / 5000)), t = Math.min(1, Math.max(0, (n + 0.25 * low - 0.36) / 0.1));
  return t * t * (3 - 2 * t);
}
// transverse dunes across a steady wind: a long gentle windward slope and a short steep slip face (~30°),
// ~190 m apart (the warp makes it 120-300), 6-20 m high, crests bent by the noise. The wind's poles sit at 60°N 20°E / 60°S 200°E, far from the landing sites.
const WIND = [0.47, 0.866, -0.171];
function dunes(px, py, pz, s, f){
  if (f <= 0 || s > 60) return 0;
  const warp = 1.6 * vnoise3(px / 700, py / 700, pz / 700, 63) + 0.6 * vnoise3(px / 260, py / 260, pz / 260, 64);
  const ph = (px * WIND[0] + py * WIND[1] + pz * WIND[2]) / 190 + warp, t = ph - Math.floor(ph);
  let y = t < 0.78 ? t / 0.78 : (1 - t) / 0.22; y = y * y * (3 - 2 * y);
  const amp = (6 + 14 * (vnoise3(px / 3000, py / 3000, pz / 3000, 65) + 0.5)) * f;
  return Math.min(1, (60 - s) / 30) * amp * (y - 0.5);              // zero mean: the field keeps the real (MOLA) mean height
}
// full elevation at a unit direction, for a vertex spacing s (detail finer than s is left out); times the exaggeration
// (1 = true height, the default). FIELD keeps the last dune-field weight for the chunk's sand colour.
let EXAG = 1, FIELD = 0;
function height(dx, dy, dz, s){
  const lat = Math.asin(Math.max(-1, Math.min(1, dy))) / D2R; let lon = Math.atan2(-dz, dx) / D2R; if (lon < 0) lon += 360;
  // (no invented dune fields either: the dark sand regions come from the real colour map; the dune code is kept for
  // when real dune outlines are added)
  const [h0, res] = molaH(lat, lon, s), px = dx * R, py = dy * R, pz = dz * R, f = FIELD = 0;
  return (h0 + detail(px, py, pz, s, res) + ripples(px, py, pz, s, f)) * EXAG;
}

// ---- one chunk: positions relative to its centre, normals, heights, plus skirts ----
function buildChunk(m){
  const { face, u0, v0, size, cx, cy, cz } = m, M = N + 3, step = size / N;
  const spacing = R * size * Math.PI / 4 / N;                    // approx metres between vertices
  const H = new Float64Array(M * M), P = new Float64Array(M * M * 3), F = new Float32Array(M * M), d = [0, 0, 0];
  for (let j = 0; j < M; j++) for (let i = 0; i < M; i++){
    cubeDir(face, u0 + (i - 1) * step, v0 + (j - 1) * step, d);
    const h = height(d[0], d[1], d[2], spacing), r = R + h, o = j * M + i;
    H[o] = h; F[o] = FIELD; P[o * 3] = d[0] * r; P[o * 3 + 1] = d[1] * r; P[o * 3 + 2] = d[2] * r;
  }
  const V = (N + 1) * (N + 1), E = 4 * (N + 1);
  const pos = new Float32Array((V + E) * 3), nrm = new Float32Array((V + E) * 3), dir = new Float32Array((V + E) * 3), hts = new Float32Array(V);
  const sand = new Float32Array((V + E) * 2);                    // dune-field weight, true elevation (for the rock strata)
  const skirt = spacing * 3 + 30;
  let k = 0;
  const put = (o, drop) => {
    const x = P[o * 3], y = P[o * 3 + 1], z = P[o * 3 + 2], l = Math.hypot(x, y, z);
    const ux = x / l, uy = y / l, uz = z / l;
    pos[k * 3] = x - ux * drop - cx; pos[k * 3 + 1] = y - uy * drop - cy; pos[k * 3 + 2] = z - uz * drop - cz;
    // normal from neighbours (central differences in 3D)
    const ax = P[(o + 1) * 3] - P[(o - 1) * 3], ay = P[(o + 1) * 3 + 1] - P[(o - 1) * 3 + 1], az = P[(o + 1) * 3 + 2] - P[(o - 1) * 3 + 2];
    const bx = P[(o + M) * 3] - P[(o - M) * 3], by = P[(o + M) * 3 + 1] - P[(o - M) * 3 + 1], bz = P[(o + M) * 3 + 2] - P[(o - M) * 3 + 2];
    let nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx; const nl = Math.hypot(nx, ny, nz) || 1;
    if (nx * ux + ny * uy + nz * uz < 0){ nx = -nx; ny = -ny; nz = -nz; }
    nrm[k * 3] = nx / nl; nrm[k * 3 + 1] = ny / nl; nrm[k * 3 + 2] = nz / nl;
    dir[k * 3] = ux; dir[k * 3 + 1] = uy; dir[k * 3 + 2] = uz; sand[k * 2] = F[o]; sand[k * 2 + 1] = H[o] / EXAG; k++;
  };
  for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++){ const o = (j + 1) * M + (i + 1); hts[j * (N + 1) + i] = H[o]; put(o, 0); }
  // skirts: the four edges again, dropped below the surface to hide cracks between levels
  const SK = [];                                                  // which grid vertex each skirt vertex copies
  for (let i = 0; i <= N; i++){ put(1 * M + (i + 1), skirt); SK.push(i); }
  for (let i = 0; i <= N; i++){ put((N + 1) * M + (i + 1), skirt); SK.push(N * (N + 1) + i); }
  for (let j = 0; j <= N; j++){ put((j + 1) * M + 1, skirt); SK.push(j * (N + 1)); }
  for (let j = 0; j <= N; j++){ put((j + 1) * M + (N + 1), skirt); SK.push(j * (N + 1) + N); }
  let mn = Infinity, mx = -Infinity; for (let i = 0; i < V; i++){ if (hts[i] < mn) mn = hts[i]; if (hts[i] > mx) mx = hts[i]; }
  const mo = new Float32Array((V + E) * 4), mo2 = new Float32Array((V + E) * 3), mon = new Float32Array((V + E) * 3);
  if (size < 2) morphTargets(m, step, spacing, P, M, nrm, mo, mo2, mon, SK);
  return { id: m.id, pos, nrm, dir, hts, mn, mx, spacing, sand, mo, mo2, mon };
}
// ---- geomorphing: where each vertex sits on the parent chunk's surface (and on the grandparent's), so the shader can
// slide a chunk into its parent's shape as it nears the distance where the two swap. Nothing pops.
// The parent has every other vertex; in between, its surface is the average of two of them, along the cell's diagonal
// (i,j)->(i+1,j+1) for cell centres, as the shared index draws it.
function lerpGrid(A, idx, i, j, out){
  const a = i >> 1, b = j >> 1, o1 = idx(a, b), o2 = idx(a + (i & 1), b + (j & 1));
  out[0] = (A[o1] + A[o2]) / 2; out[1] = (A[o1 + 1] + A[o2 + 1]) / 2; out[2] = (A[o1 + 2] + A[o2 + 2]) / 2; return out;
}
function morphTargets(m, step, spacing, P, M, nrm, mo, mo2, mon, SK){
  const { face, u0, v0, size } = m, d = [0, 0, 0], t = [0, 0, 0], H2 = N / 2, MP = H2 + 3;
  // parent vertices (with a ring around for normals), at the parent's detail
  const PP = new Float64Array(MP * MP * 3), pp = (p, q) => ((q + 1) * MP + (p + 1)) * 3;
  for (let q = -1; q <= H2 + 1; q++) for (let p = -1; p <= H2 + 1; p++){
    cubeDir(face, u0 + 2 * p * step, v0 + 2 * q * step, d); const r = R + height(d[0], d[1], d[2], 2 * spacing), o = pp(p, q);
    PP[o] = d[0] * r; PP[o + 1] = d[1] * r; PP[o + 2] = d[2] * r;
  }
  const NP = H2 + 1, np = (p, q) => (q * NP + p) * 3, PN = new Float64Array(NP * NP * 3), PD = new Float64Array(NP * NP * 3);
  for (let q = 0; q <= H2; q++) for (let p = 0; p <= H2; p++){
    const a = pp(p + 1, q), a0 = pp(p - 1, q), b = pp(p, q + 1), b0 = pp(p, q - 1), c = pp(p, q), o = np(p, q);
    const ax = PP[a] - PP[a0], ay = PP[a + 1] - PP[a0 + 1], az = PP[a + 2] - PP[a0 + 2], bx = PP[b] - PP[b0], by = PP[b + 1] - PP[b0 + 1], bz = PP[b + 2] - PP[b0 + 2];
    let nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx; const nl = Math.hypot(nx, ny, nz) || 1;
    if (nx * PP[c] + ny * PP[c + 1] + nz * PP[c + 2] < 0){ nx = -nx; ny = -ny; nz = -nz; }
    PN[o] = nx / nl; PN[o + 1] = ny / nl; PN[o + 2] = nz / nl;
  }
  // the grandparent, as offsets from the parent's surface at the parent's vertices
  if (size < 1){
    const NG = N / 4 + 1, ng = (a, b) => (b * NG + a) * 3, GG = new Float64Array(NG * NG * 3);
    for (let b = 0; b < NG; b++) for (let a = 0; a < NG; a++){
      cubeDir(face, u0 + 4 * a * step, v0 + 4 * b * step, d); const r = R + height(d[0], d[1], d[2], 4 * spacing), o = ng(a, b);
      GG[o] = d[0] * r; GG[o + 1] = d[1] * r; GG[o + 2] = d[2] * r;
    }
    for (let q = 0; q <= H2; q++) for (let p = 0; p <= H2; p++){ lerpGrid(GG, ng, p, q, t); const o = np(p, q), c = pp(p, q);
      PD[o] = t[0] - PP[c]; PD[o + 1] = t[1] - PP[c + 1]; PD[o + 2] = t[2] - PP[c + 2]; }
  }
  const pe = R * 2 * size * Math.PI / 4;                          // the parent's edge length: sets the morph distances
  for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++){
    const k = j * (N + 1) + i, o = ((j + 1) * M + (i + 1)) * 3;
    lerpGrid(PP, pp, i, j, t); mo[k * 4] = t[0] - P[o]; mo[k * 4 + 1] = t[1] - P[o + 1]; mo[k * 4 + 2] = t[2] - P[o + 2]; mo[k * 4 + 3] = pe;
    lerpGrid(PD, np, i, j, t); mo2[k * 3] = t[0]; mo2[k * 3 + 1] = t[1]; mo2[k * 3 + 2] = t[2];
    lerpGrid(PN, np, i, j, t); const l = Math.hypot(t[0], t[1], t[2]) || 1;
    mon[k * 3] = t[0] / l - nrm[k * 3]; mon[k * 3 + 1] = t[1] / l - nrm[k * 3 + 1]; mon[k * 3 + 2] = t[2] / l - nrm[k * 3 + 2];
  }
  const V = (N + 1) * (N + 1);
  for (let s = 0; s < SK.length; s++){ const k = V + s, g = SK[s];   // skirts follow their edge vertex
    for (let c = 0; c < 4; c++) mo[k * 4 + c] = mo[g * 4 + c];
    for (let c = 0; c < 3; c++){ mo2[k * 3 + c] = mo2[g * 3 + c]; mon[k * 3 + c] = mon[g * 3 + c]; } }
}

// ---- rocks for one ground cell (a square on a cube face, ~40 m), seeded by the cell, nothing stored ----
// Out: per rock [x, y, z (relative to the cell centre on the datum sphere), size, up-x, up-y, up-z, yaw, shape, shade]
const ROCK_F = 10;
function rockiness(px, py, pz){
  // broad rocky and sandy patches, more rock where the old relief is rough, little on rippled sand
  const a = vnoise3(px / 700, py / 700, pz / 700, 41) + 0.6 * vnoise3(px / 160, py / 160, pz / 160, 42);
  const sand = vnoise3(px / 240, py / 240, pz / 240, 21) + 0.5 * vnoise3(px / 97, py / 97, pz / 97, 26);
  return Math.max(0, Math.min(1, 0.55 + a * 1.3)) * (1 - 0.8 * Math.max(0, Math.min(1, (sand - 0.05) / 0.3)));
}
// tier 0: rocks and boulders (0.4-4 m), for every cell in range. tier 1: cobbles and pebbles (5-36 cm), only close by.
function buildRocks(m){
  const { face, i, j, K, tier } = m, size = 2 / Math.pow(2, K), u0 = -1 + i * size, v0 = -1 + j * size;
  const c = cubeDir(face, u0 + size / 2, v0 + size / 2, [0, 0, 0]), cx = c[0] * R, cy = c[1] * R, cz = c[2] * R;
  const seed = hsh(face * 7919 + i, j, K, 77 + tier * 1000), rnd = (() => { let s = seed || 1; return () => (s = (Math.imul(s ^ (s >>> 15), 0x2c1b3c6d) + 0x6d2b79f5) >>> 0) / 4294967296; })();
  height(c[0], c[1], c[2], 1000); const rk = rockiness(cx, cy, cz) * (1 - 0.9 * FIELD);     // few rocks on the dunes
  // a power law in size, as measured at the Viking and Pathfinder sites: many small, few large
  const n = tier ? Math.floor(rk * 1000 * (0.6 + 0.8 * rnd())) : Math.floor(Math.pow(rk, 1.5) * 45 * (0.6 + 0.8 * rnd()));
  const out = [], d = [0, 0, 0], e = [0, 0, 0], f = [0, 0, 0];
  for (let k = 0; k < n; k++){
    const uu = u0 + rnd() * size, vv = v0 + rnd() * size, t = rnd();
    const sz = tier ? 0.06 * Math.pow(1 - 0.95 * t, -0.6) : Math.min(4, 0.4 * Math.pow(1 - 0.99 * t, -0.5));
    cubeDir(face, uu, vv, d);
    const h = height(d[0], d[1], d[2], 1.3), r = R + h;
    if (tier){                                                        // small stones: just sit them on the ground
      const sink = sz * (0.15 + 0.15 * rnd());
      out.push(d[0] * (r - sink) - cx, d[1] * (r - sink) - cy, d[2] * (r - sink) - cz, sz, d[0], d[1], d[2], rnd() * 6.2832, Math.floor(rnd() * 4), rnd());
      continue;
    }
    // local slope from two nearby heights: tip the rock to lie on it
    const du = size * 0.02;
    cubeDir(face, uu + du, vv, e); cubeDir(face, uu, vv + du, f);
    const he = height(e[0], e[1], e[2], 1.3), hf = height(f[0], f[1], f[2], 1.3);
    const ax = e[0] * (R + he) - d[0] * r, ay = e[1] * (R + he) - d[1] * r, az = e[2] * (R + he) - d[2] * r;
    const bx = f[0] * (R + hf) - d[0] * r, by = f[1] * (R + hf) - d[1] * r, bz = f[2] * (R + hf) - d[2] * r;
    let nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx; const nl = Math.hypot(nx, ny, nz) || 1; nx /= nl; ny /= nl; nz /= nl;
    if (nx * d[0] + ny * d[1] + nz * d[2] < 0){ nx = -nx; ny = -ny; nz = -nz; }
    const slope = 1 - (nx * d[0] + ny * d[1] + nz * d[2]);
    if (slope > 0.6 && rnd() < 0.5) continue;                         // fewer rest on very steep ground
    // sink each rock into the ground a little
    const sink = sz * (0.15 + 0.15 * rnd());
    out.push(d[0] * r - nx * sink - cx, d[1] * r - ny * sink - cy, d[2] * r - nz * sink - cz, sz, nx, ny, nz, rnd() * 6.2832, Math.floor(rnd() * 4), rnd());
  }
  return { key: m.key, tier, gen: m.gen, cx, cy, cz, rocks: new Float32Array(out) };
}

let ready = null;
onmessage = async e => {
  const m = e.data;
  if (m.type === 'init'){ R = m.R || 3396000; MPD = R * D2R; KS = MPD / 59270; RIPPLES = m.ripples !== false;
    ready = load(m.base).then(() => postMessage({ type: 'ready' })).catch(err => postMessage({ type: 'error', msg: String(err) })); return; }
  // every request says which height exaggeration it is for (the page keeps the old planet on screen while a new one builds)
  if (m.type === 'chunk'){
    await ready;
    const sp = R * m.size * Math.PI / 4 / N; await need(chunkPoints(m.face, m.u0, m.v0, m.size, 2 * m.size / N), sp);
    EXAG = m.ex || 1;
    const r = buildChunk(m);
    postMessage({ type: 'chunk', ...r }, [r.pos.buffer, r.nrm.buffer, r.dir.buffer, r.hts.buffer, r.sand.buffer, r.mo.buffer, r.mo2.buffer, r.mon.buffer]);
  }
  if (m.type === 'rocks'){ await ready;
    const size = 2 / Math.pow(2, m.K); await need(chunkPoints(m.face, -1 + m.i * size, -1 + m.j * size, size, 0.02 * size), 1);
    EXAG = m.ex || 1; const r = buildRocks(m); postMessage({ type: 'rocks', ...r }, [r.rocks.buffer]); }
  if (m.type === 'height'){ await ready; await need([latLon([m.dx, m.dy, m.dz])], m.s || 1); EXAG = m.ex || 1; postMessage({ type: 'height', id: m.id, h: height(m.dx, m.dy, m.dz, m.s || 1) }); }
};
