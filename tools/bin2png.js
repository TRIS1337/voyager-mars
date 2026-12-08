// Converts LE int16 heightmaps (*.bin) to lossless RGB PNGs: u = v + 32768, R = u >> 8, G = u & 255, B = 0.
// usage: node bin2png.js <dataDir>   (reads sites.json for crop sizes; t16 tiles are 720x720, global4 is 1440x720)
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const dir = process.argv[2];
const crcT = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; }
const crc = b => { let c = 0xffffffff; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
function conv(file, w, h) {
  const b = fs.readFileSync(file);
  if (b.length !== w * h * 2) throw new Error(file + ' size ' + b.length + ' != ' + w * h * 2);
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) {
    const o = y * (w * 3 + 1); raw[o] = 0;
    for (let x = 0; x < w; x++) { const u = b.readInt16LE((y * w + x) * 2) + 32768; raw[o + 1 + x * 3] = u >> 8; raw[o + 2 + x * 3] = u & 255; }
  }
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2;
  const out = file.replace(/\.bin$/, '.png');
  fs.writeFileSync(out, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]));
  return fs.statSync(out).size;
}
let tot = 0;
const meta = JSON.parse(fs.readFileSync(path.join(dir, 'sites.json')));
tot += conv(path.join(dir, 'global4.bin'), 1440, 720);
for (const s of Object.values(meta.sites)) tot += conv(path.join(dir, s.file), s.cols, s.rows);
for (let tx = 0; tx < 8; tx++) for (let ty = 0; ty < 4; ty++) tot += conv(path.join(dir, 't16', `t16_${tx}_${ty}.bin`), 720, 720);
console.log('png total MB', (tot / 1048576).toFixed(1));
