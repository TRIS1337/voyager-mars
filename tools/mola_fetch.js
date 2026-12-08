// Fetches NASA MOLA MEGDR elevation (PDS Geosciences), crops landing sites with HTTP range requests,
// writes little-endian Int16 heightmaps + JSON metadata, and hillshade PNG previews for checking.
// usage: node mola_fetch.js <outDir> <previewDir>
const https = require('https'), fs = require('fs'), path = require('path'), zlib = require('zlib');
const [outDir, prevDir] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true }); fs.mkdirSync(prevDir, { recursive: true });
const BASE = 'https://pds-geosciences.wustl.edu/mgs/mgs-m-mola-5-megdr-l3-v1/mgsl_300x/';
const RB = 23040, PPD = 128, N = 1024;
const SITES = [
  { id: 'gale', lat: -4.59, lon: 137.44 },
  { id: 'jezero', lat: 18.44, lon: 77.45 },
  { id: 'olympus', lat: 18.65, lon: 226.2 },
  { id: 'valles', lat: -9.5, lon: 288.0 },
  { id: 'noctis', lat: -7.0, lon: 258.0 },
  { id: 'gusev', lat: -14.57, lon: 175.47 },
];
function get(url, range) {
  return new Promise((res, rej) => {
    const req = https.get(url, { headers: range ? { Range: range } : {} }, r => {
      if (r.statusCode >= 300) { rej(new Error(url + ' -> HTTP ' + r.statusCode)); r.resume(); return; }
      const chunks = []; r.on('data', c => chunks.push(c)); r.on('end', () => res(Buffer.concat(chunks)));
    });
    req.on('error', rej); req.setTimeout(300000, () => req.destroy(new Error('timeout')));
  });
}
function png(file, w, h, rgb) { // 8-bit RGB PNG writer
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3); }
  const crcT = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; }
  const crc = b => { let c = 0xffffffff; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(file, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
}
function shade(file, h, w, rows, dx, dy, step = 1) {
  const W = Math.floor(w / step), H = Math.floor(rows / step), out = Buffer.alloc(W * H * 3);
  let mn = Infinity, mx = -Infinity; for (const v of h) { if (v < mn) mn = v; if (v > mx) mx = v; }
  for (let y = 0; y < H; y++) for (x = 0; x < W; x++) {
    const X = x * step, Y = y * step, g = (a, b) => h[Math.min(rows - 1, Math.max(0, b)) * w + Math.min(w - 1, Math.max(0, a))];
    const gx = (g(X + 1, Y) - g(X - 1, Y)) / (2 * dx), gy = (g(X, Y + 1) - g(X, Y - 1)) / (2 * dy);
    const s = Math.max(0, Math.min(1, (-gx * 0.7 + gy * 0.7 + 1) / Math.sqrt(gx * gx + gy * gy + 1) * 0.6));
    const e = (g(X, Y) - mn) / (mx - mn + 1e-9), o = (y * W + x) * 3;
    out[o] = 255 * (0.35 + 0.65 * s) * (0.6 + 0.4 * e); out[o + 1] = 200 * (0.3 + 0.7 * s) * (0.55 + 0.45 * e); out[o + 2] = 160 * (0.3 + 0.7 * s) * (0.5 + 0.5 * e);
  }
  png(file, W, H, out); return [mn, mx];
}
var x;
(async () => {
  const meta = { ppd: PPD, radius: 3396000, sites: {} };
  // global 4 px/deg map
  const gb = await get(BASE + 'meg004/megt90n000cb.img');
  if (gb.length !== 1440 * 720 * 2) throw new Error('global size ' + gb.length);
  const g16 = new Int16Array(1440 * 720); for (let i = 0; i < g16.length; i++) g16[i] = gb.readInt16BE(i * 2);
  fs.writeFileSync(path.join(outDir, 'global4.bin'), Buffer.from(g16.buffer));
  console.log('global range', shade(path.join(prevDir, 'global4.png'), g16, 1440, 720, 14822, 14822, 2));
  for (const s of SITES) {
    const north = s.lat > 0, maxLat = north ? 44 : 0, band = Math.floor(s.lon / 90) * 90;
    const file = `meg128/megt${north ? '44n' : '00n'}${String(band).padStart(3, '0')}hb.img`;
    const cols = Math.round(N / Math.cos(s.lat * Math.PI / 180));
    const rc = Math.floor((maxLat - s.lat) * PPD), cc = Math.floor((s.lon - band) * PPD);
    const r0 = rc - N / 2, c0 = cc - Math.floor(cols / 2);
    if (r0 < 0 || r0 + N > 5632 || c0 < 0 || c0 + cols > 11520) throw new Error(s.id + ' crop outside tile');
    const t = Date.now(); const buf = await get(BASE + file, `bytes=${r0 * RB}-${(r0 + N) * RB - 1}`);
    if (buf.length !== N * RB) throw new Error(s.id + ' got ' + buf.length);
    const h = new Int16Array(N * cols);
    for (let r = 0; r < N; r++) for (let c = 0; c < cols; c++) h[r * cols + c] = buf.readInt16BE(r * RB + (c0 + c) * 2);
    fs.writeFileSync(path.join(outDir, s.id + '.bin'), Buffer.from(h.buffer));
    const latTop = maxLat - (r0 + 0.5) / PPD, lonLeft = band + (c0 + 0.5) / PPD;
    meta.sites[s.id] = { file: s.id + '.bin', rows: N, cols, latTop, lonLeft, lat: s.lat, lon: s.lon };
    const mpp = 2 * Math.PI * 3396000 / 360 / PPD;
    const rng = shade(path.join(prevDir, s.id + '.png'), h, cols, N, mpp * Math.cos(s.lat * Math.PI / 180), mpp, 2);
    meta.sites[s.id].min = rng[0]; meta.sites[s.id].max = rng[1];
    console.log(s.id, file, 'rows', r0, 'cols', c0, cols, 'elev', rng, ((Date.now() - t) / 1000).toFixed(1) + 's');
  }
  fs.writeFileSync(path.join(outDir, 'sites.json'), JSON.stringify(meta, null, 1));
})().catch(e => { console.error(e); process.exit(1); });
