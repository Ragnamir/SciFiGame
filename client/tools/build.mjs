/**
 * Stage 9 production build.
 *
 * Bundles src/main.js into dist/main.js with esbuild (browser IIFE/ESM) and
 * copies index.html into dist/, producing a self-contained page that loads
 * the game from a single script.  Run with `npm run build`.
 */

import { build } from 'esbuild';
import { mkdir, readFile, writeFile, rm } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outDir = path.join(root, 'dist');

await rm(outDir, { recursive: true, force: true });
await mkdir(outDir, { recursive: true });

await build({
  entryPoints: [path.join(root, 'src', 'main.js')],
  bundle: true,
  format: 'esm',
  target: ['es2020'],
  outfile: path.join(outDir, 'main.js'),
  sourcemap: true,
  logLevel: 'info',
  define: {
    'process.env.NODE_ENV': '"production"',
  },
});

const html = await readFile(path.join(root, 'index.html'), 'utf8');
await writeFile(
  path.join(outDir, 'index.html'),
  html.replace('src="/src/main.js"', 'src="./main.js"'),
);
// eslint-disable-next-line no-console
console.log('build ->', path.relative(root, outDir));