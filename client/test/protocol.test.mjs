import { test } from 'node:test';
import assert from 'node:assert/strict';
import pbModule from '../src/gen/game_pb.cjs';
import {
  decodeServerMessage, encodeInputBatch, encodeTimeSync, encodeLeave,
  MSG, num,
} from '../src/protocol.js';

const pb = pbModule;

const ServerMessage = pb.coopgame.ServerMessage;
const Welcome = pb.coopgame.Welcome;
const CharacterConfig = pb.coopgame.CharacterConfig;
const WorldInfo = pb.coopgame.WorldInfo;
const TimeSync = pb.coopgame.TimeSync;
const SnapshotUpdate = pb.coopgame.SnapshotUpdate;
const EntityState = pb.coopgame.EntityState;

test('decodeServerMessage handles a Welcome frame', () => {
  const w = Welcome.create({
    tick: 123456,
    playerId: 2,
    config: CharacterConfig.create({
      configSeed: 7, archetype: 'desantnik', race: 'human',
    }),
    world: WorldInfo.create({
      seed: 42, minX: -3072, maxX: 4096, groundY: 0,
      tilePx: 32, sectionTiles: 32, worldHeightTiles: 20,
    }),
    timeSync: TimeSync.create({ clientTimeMs: 100, serverTimeMs: 200, tick: 123456, tickHz: 30 }),
  });
  const bytes = ServerMessage.encode(
    ServerMessage.create({ welcome: w })).finish();
  const { body, payload } = decodeServerMessage(bytes);
  assert.equal(body, MSG.WELCOME);
  assert.equal(payload.tick, 123456); // Long normalised to plain number
  assert.equal(payload.playerId, 2);
  assert.equal(payload.world.seed, 42);
  assert.equal(payload.world.minX, -3072);
  assert.equal(payload.timeSync.tickHz, 30);
});

test('decodeServerMessage normalises entity pos/vel Longs', () => {
  const u = SnapshotUpdate.create({
    tick: 5,
    entities: [
      EntityState.create({
        entityId: 1, kind: 4,
        pos: { x: 100, y: -40 },
        vel: { x: 16, y: 0 },
        state: 0, facing: 1, health: 90,
        raceId: 'rebels', roleId: 'runner',
      }),
    ],
  });
  const bytes = ServerMessage.encode(ServerMessage.create({ update: u })).finish();
  const { body, payload } = decodeServerMessage(bytes);
  assert.equal(body, MSG.UPDATE);
  assert.equal(payload.tick, 5);
  const e = payload.entities[0];
  assert.equal(e.pos.x, 100);
  assert.equal(e.pos.y, -40);
  assert.equal(e.kind, 4);
  assert.equal(e.raceId, 'rebels');
  assert.equal(e.roleId, 'runner');
});

test('encodeInputBatch produces a decodable ClientMessage', () => {
  const bytes = encodeInputBatch({
    playerId: 2,
    inputs: [{ seq: 1, moveX: 0, moveY: 0, buttons: 2, aimX: 100, aimY: 0 }],
  });
  const cm = pb.coopgame.ClientMessage.decode(new Uint8Array(bytes));
  assert.equal(cm.body, 'inputs');
  assert.equal(cm.inputs.playerId, 2);
  assert.equal(cm.inputs.inputs[0].buttons, 2);
  assert.equal(cm.inputs.inputs[0].seq, 1);
  assert.equal(cm.inputs.inputs[0].aimX, 100);
});

test('encodeTimeSync and encodeLeave are valid messages', () => {
  const ts = pb.coopgame.ClientMessage.decode(new Uint8Array(encodeTimeSync(1, 2, 3)));
  assert.equal(ts.body, 'timeSync');
  assert.equal(num(ts.timeSync.clientTimeMs), 1);
  const lv = pb.coopgame.ClientMessage.decode(new Uint8Array(encodeLeave()));
  assert.equal(lv.body, 'leave');
});

test('num converts Long and leaves numbers alone', () => {
  assert.equal(num(5), 5);
  assert.equal(num(undefined), undefined);
  assert.equal(num({ toNumber: () => 42 }), 42);
});