import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Container, Graphics } from 'pixi.js';
import { HudView } from '../src/hudview.js';
import { Hud } from '../src/hud.js';
import { GameState, KIND, STATE_CODE } from '../src/state.js';
import { Camera } from '../src/camera.js';

function playerState(eid, playerId, x, y, opts = {}) {
  return {
    entityId: eid,
    kind: KIND.PLAYER,
    playerId,
    pos: { x, y },
    vel: { x: 0, y: 0 },
    state: opts.state ?? STATE_CODE.ALIVE,
    facing: opts.facing ?? 1,
    health: opts.health ?? 100,
    crouch: false,
  };
}

function makeState(entities, selfPlayerId) {
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 0, entities });
  s.self = { playerId: selfPlayerId };
  return s;
}

test('HudView draws one roster row per player with a health bar', () => {
  const stage = new Container();
  const hud = new Hud({});
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  const state = makeState([
    playerState(1, 2, 0, 0, { health: 80 }),
    playerState(2, 3, 0, 0, { health: 100 }),
  ], 2);
  const camera = new Camera(1280, 720);
  camera.snap();
  v.drawStatic(state, camera);
  assert.equal(v.metrics().rosterRows, 2);
  // 2 player panels + 2 bars each + self pill = enough Graphics children.
  const panels = v.root.children.filter((c) => c instanceof Graphics);
  assert.ok(panels.length >= 6, `panels + bars + self health rendered (${panels.length})`);
});

test('HudView renders self health pill', () => {
  const stage = new Container();
  const hud = new Hud({ baseHealth: 100 });
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  const state = makeState([playerState(1, 2, 0, 0, { health: 25 })], 2);
  v.drawStatic(state, new Camera(1280, 720));
  // Graphics children include the health pill rects (self health 25% visible)
  const graphics = v.root.children.filter((c) => c instanceof Graphics);
  assert.ok(graphics.length >= 5, `got ${graphics.length} graphics`);
});

test('HudView syncMarkers shows off-screen teammate arrows and hides in-frame', () => {
  const stage = new Container();
  const hud = new Hud({});
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  const camera = new Camera(1280, 720);
  camera.cx = 0; camera.cy = 0; camera.zoom = 1.5;
  camera.targetCx = 0; camera.targetCy = 0; camera.targetZoom = 1.5;
  camera.snap();
  const state = makeState([
    playerState(1, 2, 0, 0),      // self, in frame
    playerState(2, 5, -9000, 0),  // far left, off-screen -> marker
    playerState(3, 7, 40, 0),     // in frame -> no marker
  ], 2);
  v.syncMarkers(state, camera);
  assert.equal(v.metrics().markerSprites, 1);
  const mk = v._markerSprites.get(5);
  assert.ok(mk, 'off-screen player has a marker sprite');
  assert.ok(mk.g.visible);
  // Marker sits at the left edge.
  assert.ok(mk.g.position.x < 60, `x=${mk.g.position.x} near left edge`);
});

test('HudView markers hide when the player returns on-screen (TBD-2 signposting)', () => {
  const stage = new Container();
  const hud = new Hud({});
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  const camera = new Camera(1280, 720);
  camera.cx = 0; camera.cy = 0; camera.zoom = 1.5;
  camera.snap();
  const far = playerState(2, 5, -9000, 0);
  let state = makeState([playerState(1, 2, 0, 0), far], 2);
  v.syncMarkers(state, camera);
  assert.equal(v.metrics().markerSprites, 1);
  // Now the teammate runs into frame.
  far.pos.x = 10;
  state = makeState([playerState(1, 2, 0, 0), far], 2);
  v.syncMarkers(state, camera);
  assert.equal(v.metrics().markerSprites, 0);
});

test('HudView drawToasts renders toasts and prunes expired', () => {
  const stage = new Container();
  const hud = new Hud({ now: () => 1000, toastLifetimeMs: 100 });
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  const state = makeState([playerState(1, 2, 0, 0)], 2);
  hud.consumeEvent({ kind: 5, entityId: 1 }, state); // player died
  assert.ok(hud.consumeEvent, 'hud has consumeEvent');
  v.drawToasts(state, 1050);
  assert.equal(v.metrics().toasts, 1);
  v.drawToasts(state, 1200); // expired
  assert.equal(v.metrics().toasts, 0);
});

test('HudView marker labels use player names when present', () => {
  const stage = new Container();
  const hud = new Hud({});
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  const camera = new Camera(1280, 720);
  camera.cx = 0; camera.cy = 0; camera.zoom = 1.5;
  camera.snap();
  const far = playerState(2, 5, -9999, 0);
  far.name = 'Axa';
  const state = makeState([playerState(1, 2, 0, 0), far], 2);
  v.syncMarkers(state, camera);
  const mk = v._markerSprites.get(5);
  assert.equal(mk.label.text, 'Axa');
});

test('HudView minimap renders one dot per player (self + allies)', () => {
  const stage = new Container();
  const hud = new Hud({});
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  const state = makeState([
    playerState(1, 2, 0, 0),
    playerState(2, 7, 300, 40),
    playerState(3, 9, -400, 10),
  ], 2);
  const camera = new Camera(1280, 720);
  camera.cx = 0; camera.cy = 0; camera.zoom = 1.5;
  camera.snap();
  v.drawStatic(state, camera);
  const m = v.metrics();
  assert.equal(m.minimapDrawn, true);
  assert.equal(m.minimapDots, 3, `${m.minimapDots} player dots on the minimap`);
});

test('HudView renders a downed countdown for a fallen teammate, none for self', () => {
  const stage = new Container();
  const hud = new Hud({ now: () => 10_000 });
  hud.setSelf(2);
  const v = new HudView({ stage, hud, width: 1280, height: 720 });
  let self = playerState(1, 2, 0, 0);
  let mate = playerState(2, 7, 300, 40, { state: STATE_CODE.DOWNED });
  let state = makeState([self, mate], 2);
  v.drawStatic(state, new Camera(1280, 720));
  assert.equal(v.metrics().downedTimers, 1, `teammate timer drawn (got ${v.metrics().downedTimers})`);
  // The self being downed draws no teammate-timer.
  mate = playerState(2, 7, 300, 40);
  self = playerState(1, 2, 0, 0, { state: STATE_CODE.DOWNED });
  state = makeState([self, mate], 2);
  v.drawStatic(state, new Camera(1280, 720));
  assert.equal(v.metrics().downedTimers, 0);
});