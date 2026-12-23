/**
 * Stage 9 dev server.
 *
 * Serves the client over HTTP (index.html + src/** as ES modules) and proxies
 * the game-server HTTP API (`/api/*` + WebSocket `/ws`) through to a running
 * backend, so the browser never hits CORS or mixed-content issues.
 *
 * Environment:
 *   PORT        the port the client is served on    (default 5173)
 *   BACKEND     the game server origin              (default http://localhost:8080)
 *   OPEN        launch the default browser when ready (default 1)
 *   DIST        serve the built bundle in dist/ instead of src (default 0)
 */

import { createServer } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import net from 'node:net';
import tls from 'node:tls';

const PORT = Number(process.env.PORT ?? 5173);
const BACKEND = process.env.BACKEND ?? 'http://localhost:8080';
const OPEN = (process.env.OPEN ?? '1') !== '0';

const DIST = process.env.DIST === '1';
const root = fileURLToPath(new URL(DIST ? '../dist' : '..', import.meta.url));
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
};

const contentType = (p) => MIME[extname(p).toLowerCase()] ?? 'application/octet-stream';

async function serveClient(res, urlPath) {
  let rel = decodeURIComponent(urlPath);
  if (rel.endsWith('/')) rel += 'index.html';
  const abs = normalize(join(root, rel));
  if (!abs.startsWith(root)) {
    res.writeHead(403).end('forbidden');
    return;
  }
  try {
    const s = await stat(abs);
    if (s.isDirectory()) {
      res.writeHead(302, { Location: `${urlPath.replace(/\/?$/, '')}/` });
      res.end();
      return;
    }
    const body = await readFile(abs);
    res.writeHead(200, { 'Content-Type': contentType(abs) });
    res.end(body);
  } catch {
    res.writeHead(404).end('not found');
  }
}

/** Reverse proxy for the game-server HTTP API. */
async function proxyApi(req, res) {
  const url = new URL(req.url, BACKEND);
  try {
    const proxy = await fetch(url, {
      method: req.method,
      headers: {
        'content-type': req.headers['content-type'] ?? 'application/octet-stream',
        accept: req.headers.accept ?? '*/*',
      },
      body: ['GET', 'HEAD'].includes(req.method) ? undefined : req,
      duplex: 'half',
    });
    const body = Buffer.from(await proxy.arrayBuffer());
    res.writeHead(proxy.status, {
      'content-type': proxy.headers.get('content-type') ?? 'application/octet-stream',
      'content-length': body.length,
    });
    if (req.method !== 'HEAD') res.end(body);
    else res.end();
  } catch {
    res.writeHead(502).end('backend unreachable');
  }
}

/** Blind WebSocket relay: browser <-> backend /ws, raw bytes. */
function proxyWs(req, socket, head) {
  const backend = new URL('/ws', BACKEND);
  const backPort = Number(backend.port || (backend.protocol === 'https:' ? 443 : 80));
  const mod = backend.protocol === 'https:' ? tls : net;
  const up = mod.connect({ host: backend.hostname, port: backPort });
  up.on('error', () => socket.destroy());
  socket.on('error', () => up.destroy());
  socket.on('close', () => up.destroy());
  up.on('close', () => socket.destroy());

  up.on('connect', () => {
    // Forward the browser's upgrade request verbatim (keeps its
    // Sec-WebSocket-Key so the handshake completes client-side).
    const u = new URL(req.url, `http://${req.headers.host}`);
    let payload = `GET ${u.pathname}${u.search} HTTP/1.1\r\n`;
    for (const [k, v] of Object.entries(req.headers)) {
      if (k === 'proxy-connection') continue;
      payload += `${k}: ${v}\r\n`;
    }
    payload += '\r\n';
    up.write(payload);
    if (head && head.length) up.write(head);
  });
  socket.on('data', (chunk) => { try { up.write(chunk); } catch { /* closed */ } });
  up.on('data', (chunk) => { try { socket.write(chunk); } catch { /* closed */ } });
}

const server = createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host}`);
  if (url.pathname.startsWith('/api/')) {
    await proxyApi(req, res);
    return;
  }
  if (req.headers.upgrade?.toLowerCase() === 'websocket') {
    res.writeHead(426).end();
    return;
  }
  await serveClient(res, url.pathname);
});

server.on('upgrade', (req, socket, head) => {
  if (req.url?.startsWith('/ws')) proxyWs(req, socket, head);
  else socket.destroy();
});

server.listen(PORT, async () => {
  // eslint-disable-next-line no-console
  console.log(`stage9 dev server: http://localhost:${PORT}  (backend ${BACKEND})`);
  if (OPEN && process.env.CI == null) {
    const { spawn } = await import('node:child_process');
    const target = `http://localhost:${PORT}`;
    if (process.platform === 'darwin') {
      spawn('open', [target], { stdio: 'ignore', detached: true }).unref();
    } else if (process.platform === 'win32') {
      spawn('cmd', ['/c', 'start', '', target], { stdio: 'ignore', detached: true }).unref();
    } else {
      spawn('xdg-open', [target], { stdio: 'ignore', detached: true }).unref();
    }
  }
});