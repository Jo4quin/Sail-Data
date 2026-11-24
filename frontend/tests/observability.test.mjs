import test from 'node:test';
import assert from 'node:assert/strict';
import { EventEmitter } from 'node:events';
import { createObservability, errorCode, setGeneration } from '../scripts/observability.mjs';

function response(statusCode = 200) {
  const res = new EventEmitter(), headers = new Map();
  return Object.assign(res, { statusCode, headersSent: false, writableFinished: false,
    setHeader(name, value) { headers.set(name, value); },
    getHeader(name) { return headers.get(name); },
    writeHead(status, values) { this.statusCode = status; this.headersSent = true;
      for (const [key, value] of Object.entries(values)) headers.set(key, value); return this; },
    end(body) { this.body = body; this.writableFinished = true; this.emit('finish'); this.emit('close'); },
  });
}

test('request diagnostics correlate failures without logging IDs, queries, headers or notes', () => {
  let now = 0;
  const logs = [], ops = createObservability({ release: 'revision-1', clock: () => now, write: line => logs.push(JSON.parse(line)) });
  const res = response(500);
  ops.observe({ method: 'GET', url: '/api/races/private-race?token=private-secret',
    headers: { authorization: 'private-password' }, body: 'private-note' }, res);
  setGeneration(res, '1234');
  res.sailErrorCode = errorCode(new SyntaxError('private-file-and-content'));
  assert.equal(ops.snapshot().requests.inFlight, 1);
  now = 150;
  res.end('private-response');
  assert.deepEqual(ops.snapshot().requests, { completed: 1, inFlight: 0, serverErrors: 1, aborted: 0 });
  assert.equal(logs.length, 1);
  assert.equal(logs[0].requestId, res.getHeader('X-Request-Id'));
  assert.equal(logs[0].route, '/api/races/:id');
  assert.equal(logs[0].durationMs, 150);
  assert.equal(logs[0].generation, '1234');
  assert.equal(logs[0].errorCode, 'INVALID_JSON');
  assert.equal(logs[0].level, 'error');
  assert.ok(!JSON.stringify(logs).includes('private-'));
  assert.equal(ops.snapshot().lastObservedGeneration, '1234');
  assert.ok(ops.snapshot().memoryBytes.rss > 0);
});

test('aborted responses are counted once and arbitrary URLs cannot grow metric cardinality', () => {
  let now = 0;
  const ops = createObservability({ clock: () => now, write() {} });
  const aborted = response();
  ops.observe({ method: 'GET', url: '/api/races/a' }, aborted);
  now += 5;
  aborted.emit('close');
  aborted.emit('finish');
  assert.equal(ops.snapshot().requests.aborted, 1);
  assert.equal(ops.snapshot().requests.completed, 1);
  for (let i = 0; i < 1000; i++) {
    const res = response();
    ops.observe({ method: 'GET', url: `/api/races/id-${i}?anything=${i}` }, res);
    now += 1;
    res.end();
  }
  assert.equal(ops.snapshot().byRoute.length, 2);
  assert.equal(ops.snapshot().requests.inFlight, 0);
  assert.equal(ops.snapshot().requests.completed, 1001);
  for (let i = 0; i < 1000; i++) {
    const res = response();
    ops.observe({ method: 'GET', url: `/api/predictions/id-${i}?generation=${i}` }, res);
    res.end();
  }
  const predictions = ops.snapshot().byRoute.filter(row => row.route === '/api/predictions/:id');
  assert.equal(predictions.length, 1);
  assert.equal(predictions[0].count, 1000);
  assert.equal(ops.snapshot().byRoute.length, 3);
});

test('metrics are read-only, link predictor status and restart counters with each process', () => {
  const ops = createObservability({ write() {} });
  assert.equal(ops.metrics({}, response(), '/something'), false);
  const get = response();
  ops.metrics({ method: 'GET' }, get, '/health/metrics');
  assert.equal(JSON.parse(get.body).predictorStatusUrl, '/api/catalog');
  assert.equal(JSON.parse(get.body).requests.completed, 0);
  const put = response();
  ops.metrics({ method: 'PUT' }, put, '/health/metrics');
  assert.equal(put.statusCode, 405);
  const head = response();
  ops.metrics({ method: 'HEAD' }, head, '/health/metrics');
  assert.equal(head.body, undefined);
  assert.equal(errorCode({ code: 'EACCES', message: 'private path' }), 'EACCES');
  assert.equal(errorCode({ code: 'untrusted\npath' }), 'INTERNAL_ERROR');
  setGeneration(head, 'untrusted\nvalue');
  assert.equal(head.getHeader('X-Sail-Generation'), undefined);
});
