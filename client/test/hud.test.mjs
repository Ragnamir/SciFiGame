import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Hud } from '../src/hud.js';
import { GameState, KIND, STATE_CODE } from '../src/state.js';

function playerState(id, eid, pos, opts = {}) {
  return {
    entityId: eid,
    kind: KIND.PLAYER,
    playerId: id,
    pos: { x: pos[0], y: pos[1] },
    vel: { x: 0, y: 0 },
    state: opts.state ?? STATE_CODE.ALIVE,
    health: opts.health ?? 100,
    name: opts.name,
  };
}

test('roster lists players in ascending playerId order with health and self flag', () => {
  const hud = new Hud();
  hud.setSelf(2);
  const s = new GameState();
  s.applySnapshot({
    tick: 1, seed: 1,
    entities: [
      playerState(2, 7, [100, 0], { health: 55, name: 'bob' }),
      playerState(1, 3, [50, 0], { health: 100, name: 'alice' }),
    ],
  });
  const rows = hud.roster(s);
  assert.equal(rows.length, 2);
  assert.equal(rows[0].playerId, 1);
  assert.equal(rows[0].name, 'alice');
  assert.equal(rows[1].playerId, 2);
  assert.equal(rows[1].isMe, true);
  assert.equal(rows[1].health, 55);
  assert.equal(rows[1].healing, true);
});

test('roster marks downed and corpse players', () => {
  const hud = new Hud();
  const s = new GameState();
  s.applySnapshot({
    tick: 1, seed: 1,
    entities: [
      playerState(1, 1, [0, 0], { state: STATE_CODE.DOWNED }),
      playerState(2, 2, [0, 0], { state: STATE_CODE.CORPSE }),
      playerState(3, 3, [0, 0]),
    ],
  });
  const rows = hud.roster(s);
  assert.equal(rows.find((r) => r.playerId === 1).downed, true);
  assert.equal(rows.find((r) => r.playerId === 2).dead, true);
  assert.equal(rows.find((r) => r.playerId === 3).dead, false);
});

test('selfHealth returns the fraction of the self base health', () => {
  const hud = new Hud({ baseHealth: 100 });
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 1, entities: [playerState(6, 9, [0, 0], { health: 25 })] });
  s.self = { playerId: 6 };
  assert.equal(hud.selfHealth(s), 0.25);
  s.applyUpdate({ tick: 2, entities: [playerState(6, 9, [0, 0], { health: 100 })] });
  assert.equal(hud.selfHealth(s), 1);
});

test('weapons reads primary and secondary from the config', () => {
  const hud = new Hud();
  const weapons = hud.weapons({
    primary: { weaponId: 'carbine', displayName: 'Carbine', twoHanded: true, autoFire: false },
    secondary: { weaponId: 'pistol', displayName: 'Pistol' },
  });
  assert.equal(weapons.length, 2);
  assert.equal(weapons[0].name, 'Carbine');
  assert.equal(weapons[0].twoHanded, true);
});

test('minimapProject maps world to minimap pixels (y up -> minimap y down)', () => {
  const hud = new Hud();
  const view = { left: -100, right: 100, top: 200, bottom: 0 };
  const p = hud.minimapProject(0, 0, view);   // ground centre
  assert.equal(Math.round(p.x), Math.round(hud.minimap.w / 2));
  assert.equal(Math.round(p.y), Math.round(hud.minimap.h)); // bottom
  const cave = hud.minimapProject(0, 200, view); // world top
  assert.equal(cave.y, 0);
});

test('magazine lists equipped weapons with fire pattern', () => {
  const hud = new Hud({});
  const mag = hud.magazine({
    primary: { weaponId: 'carbine', displayName: 'Carbine', autoFire: true },
    secondary: { weaponId: 'pistol', displayName: 'Pistol' },
  });
  assert.equal(mag.length, 2);
  assert.equal(mag[0].label, 'Carbine (auto)');
  assert.equal(mag[1].label, 'Pistol');
});

test('downed timers start on first sight and reset on revival', () => {
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 0, entities: [
    { entityId: 1, kind: 1, playerId: 4, state: 2, pos: { x: 0, y: 0 }, vel: { x: 0, y: 0 } },
  ]});
  s.self = { playerId: 4 };
  const hud = new Hud({ now: () => 5000 });
  // First sight: the timer's start point is recorded; elapsed is still 0.
  assert.equal(hud.roster(s, 5000).find((r) => r.playerId === 4).downedMs, 0);
  // A later read at a real clock measures elapsed time since first sight.
  assert.ok(hud.roster(s, 10000).find((r) => r.playerId === 4).downedMs >= 5000);
  // Revived clears the timer entirely.
  s.applySnapshot({ tick: 2, seed: 0, entities: [
    { entityId: 1, kind: 1, playerId: 4, state: 0, pos: { x: 0, y: 0 }, vel: { x: 0, y: 0 } },
  ]});
  assert.equal(hud.roster(s, 11000).find((r) => r.playerId === 4).downed, false);
  assert.equal(hud.downedSince.has(4), false, 'downed marker cleared');
});

test('offscreenPosition returns null for players inside the view', () => {
  const hud = new Hud();
  const camera = { cx: 0, cy: 0, zoom: 1.5 };
  const inside = hud.offscreenPosition(playerState(1, 1, [10, 10]), camera, 1280, 720);
  assert.equal(inside, null);
});

test('offscreenPosition places a left-of-screen player on the left edge pointing left', () => {
  const hud = new Hud();
  const camera = { cx: 0, cy: 0, zoom: 1.5 };
  // half width = 1280/1.5/2 = 426.7; put the player far left
  const m = hud.offscreenPosition(playerState(1, 1, [-5000, 0]), camera, 1280, 720);
  assert.ok(m, 'marker expected for an off-screen player');
  assert.ok(m.x < 0.1, `x=${m.x} should hug the left edge`);
  // screen-space angle near pi (pointing left, i.e. toward the player)
  assert.ok(Math.abs(Math.abs(m.angle) - Math.PI) < 0.01, `angle=${m.angle} should point left`);
});

test('offscreenPosition places an above-frame player near the top with an upward angle', () => {
  const hud = new Hud();
  const camera = { cx: 0, cy: 0, zoom: 1.5 };
  // world y up: a player far above ground has pos.y large positive
  const m = hud.offscreenPosition(playerState(1, 1, [0, 5000]), camera, 1280, 720);
  assert.ok(m, 'marker expected');
  assert.ok(m.y < 0.1, `y=${m.y} should hug the top edge`);
  // angle near -PI/2 in screen space (pointing up)
  assert.ok(Math.abs(m.angle - -Math.PI / 2) < 0.01, `angle=${m.angle} should point up`);
});

test('consumeEvent produces toasts and filters chatty shots', () => {
  const hud = new Hud({ now: () => 1000 });
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 1, entities: [playerState(2, 7, [0, 0])] });
  hud.setSelf(2);
  const died = hud.consumeEvent({ kind: 5, entityId: 7 }, s);
  assert.equal(died.text, 'you were downed');
  assert.equal(hud.consumeEvent({ kind: 7 }, s), null); // shot fired filtered
  assert.equal(hud.consumeEvent({ kind: 9 }, s).text, 'explosion');
  assert.equal(hud.toasts.length, 2);
});

test('tickToasts prunes expired entries', () => {
  const hud = new Hud({ now: () => 1000, toastLifetimeMs: 100 });
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 1, entities: [] });
  hud.consumeEvent({ kind: 9 }, s);
  assert.equal(hud.tickToasts(1050).length, 1);
  assert.equal(hud.tickToasts(1101).length, 0);
});