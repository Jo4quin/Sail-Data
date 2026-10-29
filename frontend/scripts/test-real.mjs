import { access } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

// A delivery check must fail, rather than silently skip, when real data is absent.
try {
  await access(new URL('../.local/session.json', import.meta.url));
} catch {
  console.error('Falta .local/session.json. Ejecutá npm run connect con el dataset acordado antes de verificar las regatas reales.');
  process.exit(1);
}

const result = spawnSync(process.execPath, [
  fileURLToPath(new URL('../node_modules/@playwright/test/cli.js', import.meta.url)),
  'test', '--grep', '@real',
], {
  cwd: fileURLToPath(new URL('..', import.meta.url)),
  stdio: 'inherit',
  env: process.env,
});
if (result.error) console.error(result.error.message);
process.exit(result.status ?? 1);
