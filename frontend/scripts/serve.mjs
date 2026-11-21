import http from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';
import { libraryApi } from './library_api.mjs';
import { reviewApi } from './review_api.mjs';
import { healthApi } from './health_api.mjs';

const root = resolve(import.meta.dirname, '..', process.argv.includes('--dist') ? 'dist' : '.');
const dataDirectory = resolve(process.env.SAIL_DATA_DIR || resolve(import.meta.dirname, '..', '.local'));
const sessionFile = resolve(dataDirectory, 'session.json');
const serveLibrary = libraryApi(dataDirectory);
const reviewDirectory = resolve(process.env.SAIL_REVIEWS_DIR || resolve(dataDirectory, 'reviews'));
const serveReview = reviewApi(dataDirectory, reviewDirectory);
const serveHealth = healthApi(dataDirectory, root);
const portArg = process.argv.indexOf('--port');
const port = Number(portArg >= 0 ? process.argv[portArg + 1] : process.env.PORT || 5173);
const host = process.env.SAIL_HOST || '127.0.0.1';
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Invalid PORT');
if (!['127.0.0.1', '0.0.0.0', '::1'].includes(host)) throw new Error('Invalid SAIL_HOST');
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.json': 'application/json', '.png': 'image/png' };
const server = http.createServer(async (req, res) => {
  try {
    const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    if (await serveHealth(req, res, pathname)) return;
    if (await serveReview(req,res,new URL(req.url,'http://localhost'))) return;
    if (!['GET', 'HEAD'].includes(req.method)) { res.writeHead(405, { Allow: 'GET, HEAD' }).end(); return; }
    if (await serveLibrary(req,res,new URL(req.url,'http://localhost'))) return;
    if (pathname === '/api/session') {
      try {
        const data = await readFile(sessionFile);
        res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
        res.end(req.method === 'HEAD' ? undefined : data);
      } catch (error) {
        res.writeHead(error.code === 'ENOENT' ? 404 : 500, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
        res.end(JSON.stringify({ error: error.code === 'ENOENT' ? 'session_not_connected' : 'session_unavailable' }));
      }
      return;
    }
    const file = resolve(root, `.${pathname === '/' ? '/index.html' : pathname}`);
    if (!file.startsWith(root + sep) || pathname.split('/').some(p => p.startsWith('.')) || /(?:node_modules|tests|scripts|docs)\//.test(pathname)) {
      res.writeHead(403).end('Forbidden'); return;
    }
    if (!(await stat(file)).isFile()) throw new Error('Not a file');
    res.writeHead(200, { 'Content-Type': types[extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
    res.end(await readFile(file));
  } catch { res.writeHead(404).end('Not found'); }
});
server.on('error', error => { console.error(`No se pudo iniciar la vista previa: ${error.message}`); process.exit(1); });
server.listen(port, host, () => console.log(`Sail-Data → http://${host}:${port}`));
for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10000).unref();
});
