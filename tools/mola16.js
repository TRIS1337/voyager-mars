// Downloads MOLA MEGDR 16 px/deg global map and splits it into 8x4 tiles (45x45 deg, 720x720 px),
// little-endian Int16, row 0 = north edge. Tile name t16_<tx>_<ty>.bin, tx = lon/45 (0..7 from 0E), ty = 0..3 from 90N.
// usage: node mola16.js <outDir>
const https = require('https'), fs = require('fs'), path = require('path');
const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
const URL = 'https://pds-geosciences.wustl.edu/mgs/mgs-m-mola-5-megdr-l3-v1/mgsl_300x/meg016/megt90n000eb.img';
https.get(URL, r => {
  if (r.statusCode !== 200) { console.error('HTTP', r.statusCode); process.exit(1); }
  const ch = []; r.on('data', c => ch.push(c)); r.on('end', () => {
    const b = Buffer.concat(ch), W = 5760, H = 2880, T = 720;
    if (b.length !== W * H * 2) { console.error('size', b.length); process.exit(1); }
    let mn = 1e9, mx = -1e9;
    for (let ty = 0; ty < 4; ty++) for (let tx = 0; tx < 8; tx++) {
      const t = new Int16Array(T * T);
      for (let y = 0; y < T; y++) for (let x = 0; x < T; x++) {
        const v = b.readInt16BE(((ty * T + y) * W + tx * T + x) * 2); t[y * T + x] = v; if (v < mn) mn = v; if (v > mx) mx = v;
      }
      fs.writeFileSync(path.join(out, `t16_${tx}_${ty}.bin`), Buffer.from(t.buffer));
    }
    // sanity: Olympus Mons summit near 18.4N 226.0E should be ~21 km; Hellas floor near 42.4S 70.5E ~ -7 km
    const at = (lat, lon) => b.readInt16BE((Math.floor((90 - lat) * 16) * W + Math.floor(lon * 16)) * 2);
    console.log('range', mn, mx, 'olympus', at(18.4, 226.0), 'hellas', at(-42.4, 70.5), 'gale', at(-4.59, 137.44));
  });
}).on('error', e => { console.error(e); process.exit(1); });
