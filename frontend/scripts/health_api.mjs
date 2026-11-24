import { readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';
import { validateCatalog } from '../src/session.js';
import { errorCode, setGeneration } from './observability.mjs';

// Process health and serving readiness, not accuracy of wind or predictions.
// Full hashes/contracts are verified before the packaged server starts.
export function healthApi(directory, webRoot, release = process.env.SAIL_RELEASE || 'development') {
  return async (req, res, pathname) => {
    if (!['/health/live', '/health/ready'].includes(pathname)) return false;
    if (!['GET', 'HEAD'].includes(req.method)) {
      res.writeHead(405, { Allow: 'GET, HEAD' }).end();
      return true;
    }
    let status = 200;
    const body = { status: 'ok', release, uptimeSeconds: Math.floor(process.uptime()) };
    if (pathname === '/health/ready') {
      try {
        if (!(await stat(join(webRoot, 'index.html'))).isFile()) throw new Error('Missing UI');
        const catalog = validateCatalog(JSON.parse(await readFile(join(directory, 'catalog.json'), 'utf8')));
        setGeneration(res, catalog.generation);
        const available = catalog.races.filter(r => ['gps_ready', 'analysis_ready'].includes(r.status));
        // The maneuvers API reads this report on every request, not just at startup.
        // Check its metadata without hashing all large artifacts at each probe.
        const generationDirectory = join(directory, 'library', catalog.generation);
        const report = available.length
          ? JSON.parse(await readFile(join(generationDirectory, 'report.json'), 'utf8')) : null;
        if (available.length && report?.generation !== catalog.generation) throw new Error('Wrong report generation');
        for (const race of available) {
          if (!/^[a-f0-9]{64}$/.test(report?.races?.[race.id]?.maneuver_sha256 ?? '')) {
            throw new Error('Missing maneuver evidence');
          }
          for (const suffix of ['.json', '.maneuvers.json']) {
            if (!(await stat(join(directory, 'library', catalog.generation, `${race.id}${suffix}`))).isFile()) {
              throw new Error('Missing artifact');
            }
          }
        }
        Object.assign(body, { generation: catalog.generation, races: catalog.races.length,
          availableRaces: available.length, predictorStatusUrl: '/api/catalog' });
      } catch (error) {
        res.sailErrorCode = errorCode(error);
        status = 503;
        Object.assign(body, { status: 'not_ready', reason: 'data_or_ui_unavailable' });
      }
    }
    res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
    res.end(req.method === 'HEAD' ? undefined : JSON.stringify(body));
    return true;
  };
}
