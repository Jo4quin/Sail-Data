import { cp, mkdir, rm } from 'node:fs/promises';
import { resolve } from 'node:path';
const root = resolve(import.meta.dirname, '..');
await rm(resolve(root, 'dist'), { recursive: true, force: true });
await mkdir(resolve(root, 'dist'), { recursive: true });
for (const entry of ['index.html', 'favicon.svg', 'src']) {
  await cp(resolve(root, entry), resolve(root, 'dist', entry), { recursive: true });
}
console.log('Frontend listo en dist/. Los datos locales, tests y documentos no se incluyen.');
