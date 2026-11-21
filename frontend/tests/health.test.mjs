import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { healthApi } from '../scripts/health_api.mjs';

test('health distinguishes process liveness from missing or malformed data without exposing paths', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'sail-health-'));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const handler = healthApi(dir, dir, 'test-release');
  async function request(path, method = 'GET') {
    const result = {};
    result.handled = await handler({ method }, {
      setHeader(name, value) { result[name] = value; },
      writeHead(status, headers) { Object.assign(result, { status, headers }); return this; },
      end(body) { result.body = body; },
    }, path);
    return result;
  }
  assert.equal((await request('/other')).handled, false);
  assert.equal((await request('/health/live')).status, 200);
  assert.equal(JSON.parse((await request('/health/live')).body).release, 'test-release');
  assert.equal((await request('/health/live', 'HEAD')).body, undefined);
  assert.equal((await request('/health/ready', 'PUT')).status, 405);
  assert.equal((await request('/health/ready')).status, 503);
  await writeFile(join(dir, 'index.html'), 'test');
  await writeFile(join(dir, 'catalog.json'), '{');
  const broken = await request('/health/ready');
  assert.equal(broken.status, 503);
  assert.ok(!broken.body.includes(dir));
  const catalog = { schemaVersion: 1, generation: '123', activeRaceCount: 1,
    eventCount: 1, defaultRaceId: null, races: [{ id: 'r', eventId: 'e', event: 'Evento',
      name: 'Regata', date: '2026-01-01', status: 'unavailable', preview: [] }], exclusions: [] };
  await writeFile(join(dir, 'catalog.json'), JSON.stringify(catalog));
  const unavailable = await request('/health/ready');
  assert.equal(unavailable.status, 200, unavailable.body);
  assert.equal(JSON.parse(unavailable.body).availableRaces, 0);
  catalog.defaultRaceId = 'r'; catalog.races[0].status = 'gps_ready';
  await writeFile(join(dir, 'catalog.json'), JSON.stringify(catalog));
  await mkdir(join(dir, 'library', '123'), { recursive: true });
  await writeFile(join(dir, 'library', '123', 'r.json'), '{}');
  assert.equal((await request('/health/ready')).status, 503);
  await writeFile(join(dir, 'library', '123', 'r.maneuvers.json'), '{}');
  const ready = await request('/health/ready');
  assert.equal(ready.status, 200, ready.body);
  assert.equal(JSON.parse(ready.body).model, 'not_integrated');
  await rm(join(dir, 'library', '123', 'r.json'));
  assert.equal((await request('/health/ready')).status, 503);
  assert.equal((await request('/health/live')).status, 200);
});
