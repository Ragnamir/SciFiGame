/**
 * Stage 9 live integration test.
 *
 * Runs the real client network stack (fetch + WebSocket) against a game
 * server and checks the acceptance criteria that need the wire:
 *   - two players join the same session and both appear in each other's state
 *   - the HUD roster shows consistent server-side health for the whole team
 *   - the team camera keeps both players in frame at base zoom (TBD-2) and
 *     plans a valid zoom within [CAMERA_ZOOM_MIN, CAMERA_ZOOM_BASE]
 *
 * Skips (rather than fails) when no server is listening, so the suite stays
 * green in CI without a running backend.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { NetClient } from '../src/network.js';
import { GameState } from '../src/state.js';
import { planCameraTarget, subToPx, CAMERA_ZOOM_BASE } from '../src/camera.js';
import { Hud } from '../src/hud.js';

const SERVER = process.env.STAGE9_SERVER ?? 'http://localhost:8080';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function serverUp() {
  const net = new NetClient({ httpBase: SERVER });
  try {
    const res = await net.createSession('stage9-live-probe-' + Date.now(), 7);
    return true;
  } catch {
    return false;
  }
}

function makeState() {
  const state = new GameState();
  state.self = {};
  return state;
}

test('live two-player session: roster health is server-consistent (Stage 9)', async (t) => {
  if (!await serverUp()) {
    t.skip('no game server at ' + SERVER + ' — start it with java -jar target/…SNAPSHOT.jar');
    return;
  }
  // One NetClient per connection so close() shuts down each socket and the
  // test process can exit (a shared client would orphan the first socket).
  const http = new NetClient({ httpBase: SERVER });
  const sessionId = 'stage9-live-' + Date.now();
  await http.createSession(sessionId, 3);
  const joinA = await http.joinSession(sessionId, 'Alice');
  const joinB = await http.joinSession(sessionId, 'Bob');

  const states = [makeState(), makeState()];
  const clients = [new NetClient({ httpBase: SERVER }), new NetClient({ httpBase: SERVER })];
  t.after(() => {
    for (const c of clients) c.close();
  });
  const onMsg = (idx) => (m) => {
    const st = states[idx];
    if (m.body === 'welcome') st.applyWorldInfo(m.payload.world ?? null, m.payload.world?.layoutHash);
    else if (m.body === 'snapshot') st.applySnapshot(m.payload);
    else if (m.body === 'update') st.applyUpdate(m.payload);
  };
  await clients[0].connect(joinA.wsUrl, onMsg(0));
  await clients[1].connect(joinB.wsUrl, onMsg(1));
  await sleep(700);

  for (const st of states) {
    assert.equal(st.entities.size >= 2, true, 'each client sees at least the two players');
    assert.equal(st.players.size, 2, 'each client tracks both player ids');
  }

  const hud = new Hud({});
  hud.setSelf(joinA.playerId);
  const rows = hud.roster(states[0]);
  assert.equal(rows.length, 2, 'roster has one row per player');
  for (const row of rows) {
    const e = states[0].entities.get(states[0].players.get(row.playerId));
    assert.equal(row.health, e.health, 'roster health matches the server entity');
    assert.ok(e.health !== undefined && e.health > 0, 'health is a positive server value');
  }

  // TBD-2: with both players in one section, the team camera keeps the whole
  // team in frame at base zoom.
  const livingA = states[0].livingPlayers().map((e) => ({
    x: subToPx(e.pos.x), y: subToPx(e.pos.y),
  }));
  const world = states[0].world ?? {};
  const plan = planCameraTarget(livingA, 1280, 720, {
    groundY: world.groundY ?? 0,
    worldMinX: world.minX,
    worldMaxX: world.maxX,
  });
  assert.ok(plan.zoom <= CAMERA_ZOOM_BASE + 1e-9, 'zoom never exceeds the base');
  assert.ok(plan.zoom >= 1.0 - 1e-9, 'zoom respects the floor');
  const viewW = 1280 / plan.zoom;
  const xs = livingA.map((p) => p.x);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  assert.ok(maxX - minX <= viewW, 'whole team fits in frame at the planned zoom');
});