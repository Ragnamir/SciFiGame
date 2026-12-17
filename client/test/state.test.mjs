import { test } from 'node:test';
import assert from 'node:assert/strict';
import { GameState, KIND, STATE_CODE } from '../src/state.js';

function player(id, eid, x, y, opts = {}) {
  return {
    entityId: eid,
    kind: KIND.PLAYER,
    playerId: id,
    pos: { x, y },
    vel: { x: 0, y: 0 },
    state: opts.state ?? STATE_CODE.ALIVE,
    facing: opts.facing ?? 1,
    health: opts.health ?? 100,
    crouch: false,
  };
}

test('applySnapshot replaces the whole entity map', () => {
  const s = new GameState();
  s.applySnapshot({
    tick: 10,
    seed: 42,
    entities: [player(1, 1, 100, 0), player(1, 2, 200, 0)],
  });
  assert.equal(s.tick, 10);
  assert.equal(s.entities.size, 2);
  // same playerId overwritten: only one map entry for player 1
  assert.deepEqual([...s.players.values()], [2]);
});

test('applyUpdate upserts and honours removed ids', () => {
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 1, entities: [player(1, 1, 100, 0)] });
  s.applyUpdate({ tick: 2, entities: [player(1, 1, 120, 0)], removed: [9] });
  assert.equal(s.tick, 2);
  assert.equal(s.entities.get(1).pos.x, 120);
  assert.equal(s.entities.has(9), false);
});

test('applyUpdate removes entities listed in removed', () => {
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 1, entities: [player(1, 1, 100, 0)] });
  s.applyUpdate({ tick: 2, entities: [], removed: [1] });
  assert.equal(s.entities.size, 0);
  assert.equal(s.players.size, 0);
});

test('livingPlayers excludes corpses', () => {
  const s = new GameState();
  s.applySnapshot({
    tick: 1, seed: 1,
    entities: [
      player(1, 1, 100, 0),
      player(2, 2, 200, 0, { state: STATE_CODE.CORPSE }),
      player(3, 3, 300, 0, { state: STATE_CODE.DOWNED }),
    ],
  });
  const living = s.livingPlayers();
  assert.equal(living.length, 2);
  assert.ok(!living.some((e) => e.state === STATE_CODE.CORPSE));
});

test('events accumulate newest-first and are capped', () => {
  const s = new GameState();
  s.maxEvents = 4;
  for (let i = 0; i < 8; i++) {
    s.accumulateEvents({ events: [i] });
  }
  assert.equal(s.events.length, 4);
  assert.equal(s.events[0], 7);
});

test('selfEntity resolves via self.playerId', () => {
  const s = new GameState();
  s.applySnapshot({ tick: 1, seed: 1, entities: [player(2, 7, 100, 0)] });
  s.self = { playerId: 2 };
  const me = s.selfEntity();
  assert.equal(me.entityId, 7);
  assert.equal(me.pos.x, 100);
});