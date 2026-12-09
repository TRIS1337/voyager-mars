// Minimal static file server for local preview: node serve.js <root> <port>
const http = require('http'), fs = require('fs'), path = require('path');
const root = path.resolve(process.argv[2]), port = +process.argv[3] || 8765;
const types = { '.html': 'text/html; charset=utf-8', '.jpg': 'image/jpeg', '.png': 'image/png', '.js': 'text/javascript' };
http.createServer((req, res) => {
  let p = decodeURIComponent(req.url.split('?')[0]);
  if (p.endsWith('/')) p += 'index.html';
  // /voyager-data/ is the data repository, cloned next to this one (as on GitHub Pages: tris1337.github.io/voyager-data/)
  const dataRoot = path.resolve(root, '..', 'voyager-data'), isData = p.startsWith('/voyager-data/');
  const base = isData ? dataRoot : root, f = path.join(base, isData ? p.slice('/voyager-data'.length) : p);
  if (!f.startsWith(base)) { res.writeHead(403); return res.end(); }
  fs.readFile(f, (err, data) => {
    if (err) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    res.end(data);
  });
}).listen(port, '127.0.0.1', () => console.log('serving ' + root + ' on http://127.0.0.1:' + port));
