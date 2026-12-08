// Terrain worker for the Mars explorer.
// Builds one quadtree chunk of the planet at a time: a (N+1)x(N+1) grid on a cube-sphere face, with
// elevation from NASA MOLA (16 px/deg everywhere, 128 px/deg at the six landing sites) and, below the
// resolution of the data, seeded procedural detail (rolling relief, craters, ripples). The detail is a pure
// function of the 3D position on Mars, so the same place always gets exactly the same rocks and craters
// and nothing has to be stored.
'use strict';
const R = 3396000;               // Mars mean radius used by MOLA (m)
const N = 32;                    // grid cells per chunk side
const D2R = Math.PI / 180;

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
  G = new Int16Array(GW * GH);
  const jobs = [];
  for (let ty = 0; ty < 4; ty++) for (let tx = 0; tx < 8; tx++) jobs.push(decodePng(`${base}t16/t16_${tx}_${ty}.png`).then(t => {
    for (let y = 0; y < 720; y++) G.set(t.a.subarray(y * 720, y * 720 + 720), (ty * 720 + y) * GW + tx * 720);
  }));
  await Promise.all(jobs);
  const meta = await (await fetch(base + 'sites.json')).json();
  await Promise.all(Object.entries(meta.sites).map(async ([id, s]) => {
    const t = await decodePng(`${base}${id}.png`);
    SITES.push({ id, a: t.a, w: t.w, h: t.h, latTop: s.latTop, lonLeft: s.lonLeft, ppd: meta.ppd });
  }));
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
function molaH(lat, lon){
  let h = globalAt(lon * 16 - 0.5, (90 - lat) * 16 - 0.5), res = 3704;
  for (const S of SITES){
    const x = (lon - S.lonLeft) * S.ppd - 0.5, y = (S.latTop - lat) * S.ppd - 0.5;
    const e = Math.min(x, y, S.w - 1 - x, S.h - 1 - y); if (e <= 2) continue;
    const w = e >= 60 ? 1 : (e - 2) / 58, ws = w * w * (3 - 2 * w);
    h += (cropAt(S, x, y) - h) * ws; res = 3704 + (463 - 3704) * ws;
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
// craters: one candidate per 3D cell at five sizes; bowl, raised rim, fading ejecta
function craters(px, py, pz, s, res){
  let h = 0, C = 16000;
  for (let j = 0; j < 5; j++, C *= 0.125){
    if (C * 0.4 < 2 * s) break;
    const gx = Math.floor(px / C - 0.5), gy = Math.floor(py / C - 0.5), gz = Math.floor(pz / C - 0.5), pr = 0.42 + 0.1 * j;
    for (let dz = 0; dz <= 1; dz++) for (let dy = 0; dy <= 1; dy++) for (let dx = 0; dx <= 1; dx++){
      const cx = gx + dx, cy = gy + dy, cz = gz + dz, hh = hsh(cx, cy, cz, j + 101);
      if ((hh & 1023) > pr * 1024 * 0.75) continue;
      const r3 = h01(cx, cy, cz, j + 201), D = C * (0.05 + 0.35 * r3 * r3 * r3);
      const wl = Math.min(1, Math.max(0, (D - 2 * s) / (2 * s))) * Math.min(1, Math.max(0, (10 * res - D) / (5 * res)));
      if (wl <= 0) continue;
      // centre: a random point in the cell, pushed onto the sphere
      let ex = (cx + 0.1 + 0.8 * h01(cx, cy, cz, j + 301)) * C, ey = (cy + 0.1 + 0.8 * h01(cx, cy, cz, j + 401)) * C, ez = (cz + 0.1 + 0.8 * h01(cx, cy, cz, j + 501)) * C;
      const el = Math.hypot(ex, ey, ez); ex *= R / el; ey *= R / el; ez *= R / el;
      const r = Math.hypot(px - ex, py - ey, pz - ez) / (0.5 * D); if (r >= 2.5) continue;
      const g2 = (0.25 + 0.75 * h01(cx, cy, cz, j + 601)) * D * wl;
      h += r < 1 ? g2 * (0.24 * r * r - 0.2) : g2 * 0.04 * (1 / (r * r * r) - 0.064) / 0.936;
    }
  }
  return h;
}
function ripples(px, py, pz, s){
  if (s > 1.2) return 0;
  const sand = vnoise3(px / 240, py / 240, pz / 240, 21) + 0.5 * vnoise3(px / 97, py / 97, pz / 97, 26);
  const k = Math.min(1, Math.max(0, (sand - 0.05) / 0.3)); if (k <= 0) return 0;
  const ph = (px * 0.8 + pz * 0.6 + py * 0.3) * (6.2831853 / 5.5) + 3 * vnoise3(px / 31, py / 31, pz / 31, 8);
  return k * Math.min(1, (1.2 - s) / 0.6) * 0.09 * (Math.pow(0.5 + 0.5 * Math.sin(ph), 1.6) - 0.4);
}
// full elevation at a unit direction, for a vertex spacing s (detail finer than s is left out)
function height(dx, dy, dz, s){
  const lat = Math.asin(Math.max(-1, Math.min(1, dy))) / D2R; let lon = Math.atan2(-dz, dx) / D2R; if (lon < 0) lon += 360;
  const [h0, res] = molaH(lat, lon), px = dx * R, py = dy * R, pz = dz * R;
  return h0 + detail(px, py, pz, s, res) + craters(px, py, pz, s, res) + ripples(px, py, pz, s);
}

// ---- one chunk: positions relative to its centre, normals, heights, plus skirts ----
function buildChunk(m){
  const { face, u0, v0, size, cx, cy, cz } = m, M = N + 3, step = size / N;
  const spacing = R * size * Math.PI / 4 / N;                    // approx metres between vertices
  const H = new Float64Array(M * M), P = new Float64Array(M * M * 3), d = [0, 0, 0];
  for (let j = 0; j < M; j++) for (let i = 0; i < M; i++){
    cubeDir(face, u0 + (i - 1) * step, v0 + (j - 1) * step, d);
    const h = height(d[0], d[1], d[2], spacing), r = R + h, o = j * M + i;
    H[o] = h; P[o * 3] = d[0] * r; P[o * 3 + 1] = d[1] * r; P[o * 3 + 2] = d[2] * r;
  }
  const V = (N + 1) * (N + 1), E = 4 * (N + 1);
  const pos = new Float32Array((V + E) * 3), nrm = new Float32Array((V + E) * 3), dir = new Float32Array((V + E) * 3), hts = new Float32Array(V);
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
    dir[k * 3] = ux; dir[k * 3 + 1] = uy; dir[k * 3 + 2] = uz; k++;
  };
  for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++){ const o = (j + 1) * M + (i + 1); hts[j * (N + 1) + i] = H[o]; put(o, 0); }
  // skirts: the four edges again, dropped below the surface to hide cracks between levels
  for (let i = 0; i <= N; i++) put(1 * M + (i + 1), skirt);
  for (let i = 0; i <= N; i++) put((N + 1) * M + (i + 1), skirt);
  for (let j = 0; j <= N; j++) put((j + 1) * M + 1, skirt);
  for (let j = 0; j <= N; j++) put((j + 1) * M + (N + 1), skirt);
  let mn = Infinity, mx = -Infinity; for (let i = 0; i < V; i++){ if (hts[i] < mn) mn = hts[i]; if (hts[i] > mx) mx = hts[i]; }
  return { id: m.id, pos, nrm, dir, hts, mn, mx, spacing };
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
  const rk = rockiness(cx, cy, cz);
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
  return { key: m.key, tier, cx, cy, cz, rocks: new Float32Array(out) };
}

let ready = null;
onmessage = async e => {
  const m = e.data;
  if (m.type === 'init'){ ready = load(m.base).then(() => postMessage({ type: 'ready' })).catch(err => postMessage({ type: 'error', msg: String(err) })); return; }
  if (m.type === 'chunk'){
    await ready;
    const r = buildChunk(m);
    postMessage({ type: 'chunk', ...r }, [r.pos.buffer, r.nrm.buffer, r.dir.buffer, r.hts.buffer]);
  }
  if (m.type === 'rocks'){ await ready; const r = buildRocks(m); postMessage({ type: 'rocks', ...r }, [r.rocks.buffer]); }
  if (m.type === 'height'){ await ready; postMessage({ type: 'height', id: m.id, h: height(m.dx, m.dy, m.dz, m.s || 1) }); }
};
