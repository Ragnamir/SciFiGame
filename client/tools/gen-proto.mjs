/**
 * Regenerates src/gen/game_pb.cjs from the server's game.proto.
 * Static commonjs module so Node tests and the browser bundle share it.
 */
import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const outDir = path.join(root, 'src', 'gen');
mkdirSync(outDir, { recursive: true });

const pbjs = path.join(root, 'node_modules', '.bin', 'pbjs');
const proto = path.resolve(root, '..', 'server', 'src', 'main', 'proto', 'game.proto');
const out = path.join(outDir, 'game_pb.cjs');

execFileSync(pbjs, [
  '-t', 'static-module',
  '-w', 'commonjs',
  '-o', out,
  proto,
], { stdio: 'inherit' });

console.log('proto ->', path.relative(root, out));