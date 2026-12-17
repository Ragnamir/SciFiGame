/**
 * Client network layer: HTTP control plane (create/join/status) plus the
 * WebSocket game transport.  Transports are injected so the module runs in
 * Node tests without a browser: pass a `fetchImpl` and a `WebSocket`-like
 * factory (`.open()`, `send(data)`, `close()`, `addEventListener`).
 *
 * Wire notes (server contract, see `server/src/main/proto/game.proto`):
 * - HTTP bodies are protobuf binary (or `?format=json` — we use binary).
 * - Every WS BinaryFrame carries exactly one serialized ServerMessage.
 * - The server replies to a TimeSync request on demand (one outstanding);
 *   we send one every `TIME_SYNC_PERIOD_MS` to keep the RTT estimate fresh.
 */

import {
  decodeServerMessage, encodeTimeSync, encodeLeave, num,
} from './protocol.js';
import { PROTOCOL_VERSION } from './constants.js';
import pbModule from './gen/game_pb.cjs';

const pb = pbModule;

const ErrorCodeName = pb.coopgame.ErrorCode;

/** Reverse map: numeric proto enum -> stable string name for NetClientError.code. */
function errorCodeName(code) {
  for (const k of Object.keys(ErrorCodeName)) {
    if (ErrorCodeName[k] === code) return k;
  }
  return `UNKNOWN(${code})`;
}

export class NetClientError extends Error {
  constructor(code, message, httpStatus) {
    super(message || `request failed (code ${code})`);
    this.name = 'NetClientError';
    this.code = code;
    this.httpStatus = httpStatus;
  }
}

async function toBytes(res) {
  const buf = await res.arrayBuffer();
  return new Uint8Array(buf);
}

export class NetClient {
  /**
   * @param opts.httpBase server origin, e.g. 'http://localhost:8011'
   * @param opts.fetchImpl fetch implementation (defaults to globalThis.fetch)
   * @param opts.WebSocketImpl WebSocket-like class (defaults to globalThis.WebSocket)
   */
  constructor(opts = {}) {
    this.httpBase = (opts.httpBase || '').replace(/\/$/, '');
    this.fetchImpl = opts.fetchImpl || globalThis.fetch?.bind(globalThis);
    if (!this.fetchImpl) throw new Error('No fetch implementation available');
    const WSI = opts.WebSocketImpl || globalThis.WebSocket;
    if (!WSI) throw new Error('No WebSocket implementation available');
    this.WebSocketImpl = WSI;
    this.ws = null;
    this.binaryType = 'arraybuffer';
  }

  async request(method, path, message, expectType) {
    let body = undefined;
    const headers = { 'Content-Type': 'application/octet-stream' };
    if (message) {
      body = message.constructor.encode(message).finish();
    } else if (method === 'POST') {
      body = new Uint8Array(0);
    }
    const res = await this.fetchImpl(`${this.httpBase}${path}`, { method, headers, body });
    if (!res.ok) {
      let err = new NetClientError('BAD_REQUEST', `http ${res.status}`, res.status);
      try {
        const bytes = await toBytes(res);
        const e = pb.coopgame.Error.decode(bytes);
        err = new NetClientError(errorCodeName(e.code), e.message, res.status);
      } catch {
        // keep the generic http error
      }
      throw err;
    }
    const bytes = await toBytes(res);
    if (!expectType) return null;
    return expectType.decode(bytes);
  }

  /** POST /api/sessions — create a session (must have a sessionId). */
  async createSession(sessionId, seed = 0) {
    const req = pb.coopgame.CreateSessionRequest.create({ sessionId, seed });
    const res = await this.request('POST', '/api/sessions', req,
      pb.coopgame.CreateSessionResponse);
    return {
      sessionId: res.sessionId,
      seed: num(res.seed),
      wsUrl: res.wsUrl,
      protocolVersion: num(res.protocolVersion),
      tickHz: num(res.tickHz),
    };
  }

  /** POST /api/sessions/{id}/join */
  async joinSession(sessionId, name) {
    const req = pb.coopgame.JoinSessionRequest.create({ name });
    const res = await this.request('POST',
      `/api/sessions/${encodeURIComponent(sessionId)}/join`, req,
      pb.coopgame.JoinSessionResponse);
    return {
      sessionId: res.sessionId,
      playerId: num(res.playerId),
      token: res.token,
      wsUrl: res.wsUrl,
      seed: num(res.seed),
      protocolVersion: num(res.protocolVersion),
      config: res.config ? { ...res.config } : undefined,
      joinTick: num(res.joinTick),
    };
  }

  /** GET /api/sessions/{id} */
  async status(sessionId) {
    const res = await this.request('GET',
      `/api/sessions/${encodeURIComponent(sessionId)}`, null,
      pb.coopgame.SessionStatus);
    return {
      sessionId: res.sessionId,
      state: res.state,
      tick: num(res.tick),
      players: num(res.players),
      reserved: num(res.reserved),
      seed: num(res.seed),
      protocolVersion: num(res.protocolVersion),
      maxPlayers: num(res.maxPlayers),
      tickHz: num(res.tickHz),
    };
  }

  /**
   * GET /api/assets/manifest — the baked formal/fallback asset manifest.
   *
   * Unlike every other control-plane call this endpoint returns plain JSON
   * (not protobuf): it is the serialized `assets/baked_manifest.json` the
   * asset board wrote at build time.  Resolves to `null` when the server has
   * no baked manifest (a build that skipped the asset gate).
   */
  async fetchAssetManifest() {
    const res = await this.fetchImpl(`${this.httpBase}/api/assets/manifest`, {
      method: 'GET',
      headers: { accept: 'application/json' },
    });
    if (!res.ok) return null;
    return res.json();
  }

  /**
   * Open the WebSocket game transport.  `wsUrl` is the one from the join
   * response (already carries the session + token query).  `onMessage(msg)`
   * receives `{ body, payload }` from decodeServerMessage.
   * Resolves once the socket is open.
   */
  async connect(wsUrl, onMessage) {
    return new Promise((resolve, reject) => {
      const ws = new this.WebSocketImpl(wsUrl);
      this.ws = ws;
      try { ws.binaryType = this.binaryType; } catch { /* no-op */ }
      ws.addEventListener('open', () => resolve(ws));
      ws.addEventListener('error', (ev) => reject(new Error('websocket error')));
      ws.addEventListener('message', (ev) => {
        let data = ev.data;
        if (data && typeof data.arrayBuffer === 'function' && !(data instanceof ArrayBuffer)) {
          // Blob in browsers
          data.arrayBuffer().then((ab) => {
            onMessage(decodeServerMessage(ab));
          }).catch(() => { /* dropped frame */ });
          return;
        }
        onMessage(decodeServerMessage(data));
      });
    });
  }

  isOpen() {
    return !!(this.ws && this.ws.readyState === 1 /* OPEN */);
  }

  send(bytesOrMessage) {
    if (!this.isOpen()) return false;
    const bytes = bytesOrMessage instanceof Uint8Array
      ? bytesOrMessage
      : bytesOrMessage.constructor.encode(bytesOrMessage).finish();
    try {
      // Browsers accept Uint8Array (treated as its buffer); Node ws accepts it.
      this.ws.send(bytes);
      return true;
    } catch {
      return false;
    }
  }

  sendTimeSync(clientTimeMs, serverTimeMs, tick) {
    return this.send(encodeTimeSync(clientTimeMs, serverTimeMs, tick));
  }

  leave() {
    if (this.ws) {
      try { this.ws.send(encodeLeave()); } catch { /* ignore */ }
    }
  }

  close() {
    if (this.ws) {
      try { this.ws.close(); } catch { /* ignore */ }
      this.ws = null;
    }
  }
}

export { PROTOCOL_VERSION };

export default { NetClient, NetClientError, PROTOCOL_VERSION };