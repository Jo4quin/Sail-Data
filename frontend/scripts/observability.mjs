import { randomUUID } from 'node:crypto';

const methods = new Set(['GET', 'HEAD', 'PUT', 'POST', 'DELETE', 'PATCH', 'OPTIONS']);
const directRoutes = new Set(['/', '/api/catalog', '/api/session', '/health/live', '/health/ready', '/health/metrics']);

// Bounded route labels: never collect query strings, race IDs, names or bodies.
function routeLabel(rawUrl) {
  try {
    const path = new URL(rawUrl, 'http://localhost').pathname;
    if (directRoutes.has(path)) return path;
    for (const kind of ['races', 'maneuvers', 'reviews', 'predictions']) {
      if (path.startsWith(`/api/${kind}/`)) return `/api/${kind}/:id`;
    }
    if (path.startsWith('/src/') || path === '/favicon.svg') return 'static';
    return 'other';
  } catch { return 'invalid_url'; }
}

export function errorCode(error) {
  if (/^E[A-Z0-9_]{1,40}$/.test(error?.code)) return error.code;
  if (error instanceof SyntaxError) return 'INVALID_JSON';
  if (error instanceof URIError) return 'INVALID_URL';
  return 'INTERNAL_ERROR';
}

export function setGeneration(res, generation) {
  if (/^\d{1,30}$/.test(generation)) res.setHeader('X-Sail-Generation', generation);
}

export function createObservability({ release = process.env.SAIL_RELEASE || 'development',
  clock = () => performance.now(), write = line => process.stdout.write(`${line}\n`) } = {}) {
  const startedAt = new Date().toISOString(), start = clock(), rows = new Map();
  const totals = { completed: 0, inFlight: 0, serverErrors: 0, aborted: 0 };
  let lastObservedGeneration = null;
  const emit = (event, level, fields) => write(JSON.stringify({ schemaVersion: 1,
    timestamp: new Date().toISOString(), level, event, release, ...fields }));

  function observe(req, res) {
    const begin = clock(), requestId = randomUUID(), route = routeLabel(req.url);
    const method = methods.has(req.method) ? req.method : 'OTHER';
    let recorded = false;
    totals.inFlight++;
    res.setHeader('X-Request-Id', requestId);
    const record = aborted => {
      if (recorded) return;
      recorded = true;
      totals.inFlight--;
      totals.completed++;
      const status = aborted && !res.headersSent ? null : res.statusCode;
      const outcome = aborted ? 'aborted' : `${Math.floor(status / 100)}xx`;
      const durationMs = Math.max(0, clock() - begin);
      const generation = res.getHeader('X-Sail-Generation');
      if (generation) lastObservedGeneration = generation;
      if (aborted) totals.aborted++;
      if (!aborted && status >= 500) totals.serverErrors++;
      const key = `${method} ${route} ${outcome}`;
      const row = rows.get(key) || { method, route, outcome, count: 0, totalMs: 0, maxMs: 0 };
      row.count++; row.totalMs += durationMs; row.maxMs = Math.max(row.maxMs, durationMs);
      rows.set(key, row);
      emit('http_request', status >= 500 ? 'error' : aborted || status >= 400 ? 'warn' : 'info',
        { requestId, method, route, status, outcome, durationMs: Math.round(durationMs * 1000) / 1000,
          generation: generation || null, errorCode: res.sailErrorCode || null });
    };
    res.once('finish', () => record(false));
    res.once('close', () => record(!res.writableFinished));
  }

  function snapshot() {
    const memory = process.memoryUsage();
    return { schemaVersion: 1, release, startedAt, uptimeSeconds: (clock() - start) / 1000,
      predictorStatusUrl: '/api/catalog', lastObservedGeneration,
      memoryBytes: { rss: memory.rss, heapUsed: memory.heapUsed, heapTotal: memory.heapTotal },
      requests: { ...totals }, byRoute: [...rows.values()].map(row => ({ ...row,
        meanMs: row.totalMs / row.count })) };
  }

  function metrics(req, res, pathname) {
    if (pathname !== '/health/metrics') return false;
    if (!['GET', 'HEAD'].includes(req.method)) {
      res.writeHead(405, { Allow: 'GET, HEAD' }).end(); return true;
    }
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
    res.end(req.method === 'HEAD' ? undefined : JSON.stringify(snapshot()));
    return true;
  }
  return { observe, snapshot, metrics,
    lifecycle: (event, fields = {}) => emit(event, event.endsWith('_failed') ? 'error' : 'info', fields) };
}
