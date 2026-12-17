import { test } from 'node:test';
import assert from 'node:assert/strict';
import { NetClient, NetClientError } from '../src/network.js';
import { encodeInputBatch, encodeTimeSync, decodeServerMessage, MSG } from '../src/protocol.js';
import pbModule from '../src/gen/game_pb.cjs';

const pb = pbModule;

function mockResponse(status, bodyBytes, ok = status >= 200 && status < 300) {
  return {
    ok,
    status,
    async arrayBuffer() { return bodyBytes; },
  };
}

function encodeMessage(type, obj) {
  // fromObject resolves enum string names (create() does not).
  return type.encode(type.fromObject(obj)).finish();
}

/** A fake fetch that records requests and answers from a route table. */
function mockFetch(routes) {
  const calls = [];
  const impl = async (url, opts = {}) => {
    calls.push({ url, method: opts.method || 'GET', body: opts.body });
    for (const r of routes) {
      if (r.test(url, opts)) return r.handle(url, opts);
    }
    return mockResponse(404, new Uint8Array(0), false);
  };
  impl.calls = calls;
  return impl;
}

/** Minimal WebSocket stand-in recording sent frames. */
class MockWS {
  constructor(url) {
    this.url = url;
    this.readyState = 0; // CONNECTING
    this.listeners = {};
    this.sent = [];
  }
  addEventListener(ev, fn) {
    (this.listeners[ev] ||= []).push(fn);
  }
  fire(ev, arg) {
    for (const fn of this.listeners[ev] || []) fn(arg);
  }
  openNow() { this.readyState = 1; this.fire('open'); }
  send(data) { this.sent.push(data); }
  close() { this.readyState = 3; this.fire('close'); }
}

const WELCOME = pb.coopgame.Welcome.create({
  tick: 10,
  playerId: 2,
  config: pb.coopgame.CharacterConfig.create({ configSeed: 7, archetype: 'desantnik' }),
  world: pb.coopgame.WorldInfo.create({ seed: 42, minX: -3072, maxX: 3072, groundY: 0 }),
  timeSync: pb.coopgame.TimeSync.create({ clientTimeMs: 1, serverTimeMs: 2, tick: 10, tickHz: 30 }),
});

test('createSession encodes a binary CreateSessionRequest and decodes the response', async () => {
  const resp = encodeMessage(pb.coopgame.CreateSessionResponse, {
    sessionId: 'abc', seed: 99, wsUrl: 'ws://h/ws?session=abc',
    protocolVersion: 1, tickHz: 30,
  });
  const fetchImpl = mockFetch([{
    test: (url, opts) => url === 'http://h:8011/api/sessions' && opts.method === 'POST',
    handle: () => mockResponse(201, resp),
  }]);
  const c = new NetClient({ httpBase: 'http://h:8011', fetchImpl, WebSocketImpl: MockWS });
  const out = await c.createSession('abc', 99);
  assert.equal(out.wsUrl, 'ws://h/ws?session=abc');
  assert.equal(out.seed, 99);
  assert.equal(out.tickHz, 30);
  // The recorded body must be a valid CreateSessionRequest.
  const req = pb.coopgame.CreateSessionRequest.decode(fetchImpl.calls[0].body);
  assert.equal(req.sessionId, 'abc');
  assert.equal(req.seed, 99);
});

test('joinSession decodes config and the token-carrying wsUrl', async () => {
  const resp = encodeMessage(pb.coopgame.JoinSessionResponse, {
    sessionId: 'abc', playerId: 3,
    token: 'tok123',
    wsUrl: 'ws://h/ws?session=abc&token=tok123',
    seed: 5, protocolVersion: 1,
    config: pb.coopgame.CharacterConfig.create({
      configSeed: 1, archetype: 'desantnik', race: 'human',
      primary: pb.coopgame.WeaponSlot.create({ weaponId: 'carbine' }),
    }),
    joinTick: 12,
  });
  const fetchImpl = mockFetch([{
    test: (url, opts) => url === 'http://h:8011/api/sessions/abc/join' && opts.method === 'POST',
    handle: () => mockResponse(200, resp),
  }]);
  const c = new NetClient({ httpBase: 'http://h:8011', fetchImpl, WebSocketImpl: MockWS });
  const out = await c.joinSession('abc', 'desantnik');
  assert.equal(out.playerId, 3);
  assert.equal(out.token, 'tok123');
  assert.equal(out.joinTick, 12);
  assert.equal(out.config.primary.weaponId, 'carbine');
});

test('status reads the numeric tick and state', async () => {
  const resp = encodeMessage(pb.coopgame.SessionStatus, {
    sessionId: 'abc', state: 'RUNNING', tick: 7400, players: 2, reserved: 0,
    seed: 1, protocolVersion: 1, maxPlayers: 4, tickHz: 30,
  });
  const fetchImpl = mockFetch([{
    test: (url) => url === 'http://h:8011/api/sessions/abc',
    handle: () => mockResponse(200, resp),
  }]);
  const c = new NetClient({ httpBase: 'http://h:8011', fetchImpl, WebSocketImpl: MockWS });
  const s = await c.status('abc');
  assert.equal(s.state, 'RUNNING');
  assert.equal(s.tick, 7400);
  assert.equal(s.maxPlayers, 4);
});

test('HTTP errors decode into NetClientError with the server code', async () => {
  const errBody = encodeMessage(pb.coopgame.Error, { code: 'SESSION_FULL', message: 'no room' });
  const fetchImpl = mockFetch([{
    test: () => true,
    handle: () => mockResponse(409, errBody),
  }]);
  const c = new NetClient({ httpBase: 'http://h:8011', fetchImpl, WebSocketImpl: MockWS });
  await assert.rejects(
    c.joinSession('abc', 'x'),
    (e) => e instanceof NetClientError && e.code === 'SESSION_FULL' && e.httpStatus === 409,
  );
});

test('connect opens the ws, reports the open, and dispatches decoded messages', async () => {
  const fetchImpl = mockFetch([]);
  let wsInstance;
  const WSCtor = class extends MockWS {
    constructor(url) { super(url); wsInstance = this; }
  };
  const c = new NetClient({ httpBase: 'http://h', fetchImpl, WebSocketImpl: WSCtor });
  let resolveMsg;
  const msgP = new Promise((res) => { resolveMsg = res; });
  const openP = c.connect('ws://h/ws', (msg) => resolveMsg(msg));
  wsInstance.openNow();
  await openP;
  // warp: dispatch a Welcome binary frame
  const welcomeFrame = encodeMessage(pb.coopgame.ServerMessage, { welcome: WELCOME });
  wsInstance.fire('message', { data: welcomeFrame });
  const msg = await msgP;
  assert.equal(msg.body, MSG.WELCOME);
  assert.equal(msg.payload.playerId, 2);
});

test('send emits bytes for an encoded ClientMessage', async () => {
  const fetchImpl = mockFetch([]);
  let wsInstance;
  const WSCtor = class extends MockWS {
    constructor(url) { super(url); wsInstance = this; }
  };
  const c = new NetClient({ httpBase: 'http://h', fetchImpl, WebSocketImpl: WSCtor });
  const openP = c.connect('ws://h/ws', () => {});
  wsInstance.openNow();
  await openP;
  const ok = c.send(encodeInputBatch({ playerId: 2, inputs: [{ seq: 1, moveX: 1 }] }));
  assert.equal(ok, true);
  assert.equal(wsInstance.sent.length, 1);
  const decoded = pb.coopgame.ClientMessage.decode(new Uint8Array(wsInstance.sent[0]));
  assert.equal(decoded.inputs.playerId, 2);
  assert.equal(decoded.inputs.inputs[0].seq, 1);
});

test('sendTimeSync uses the encoded timeSync message', async () => {
  const fetchImpl = mockFetch([]);
  let wsInstance;
  const WSCtor = class extends MockWS {
    constructor(url) { super(url); wsInstance = this; }
  };
  const c = new NetClient({ httpBase: 'http://h', fetchImpl, WebSocketImpl: WSCtor });
  const openP = c.connect('ws://h/ws', () => {});
  wsInstance.openNow();
  await openP;
  c.sendTimeSync(100, 200, 30);
  const decoded = pb.coopgame.ClientMessage.decode(new Uint8Array(wsInstance.sent[0]));
  assert.equal(decoded.timeSync.clientTimeMs.toNumber(), 100);
  assert.equal(decoded.timeSync.tick.toNumber(), 30);
});