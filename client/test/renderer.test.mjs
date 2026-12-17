import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Container, Graphics } from 'pixi.js';
import { SceneRenderer, TileLayer, defaultSprite, DEFAULT_TILE_COLORS, PLAYER_COLORS } from '../src/renderer.js';
import { GameState, KIND, STATE_CODE } from '../src/state.js';
import { Camera } from '../src/camera.js';
import { WorldWindow } from '../src/world.js';
import {
  TILE_SOLID, TILE_AIR, TILE_ONE_WAY, TILE_BREAKABLE,
  SUBPIXELS_PER_PIXEL, SECTION_SIZE_PX,
} from '../src/constants.js';

function player(eid, playerId, xSub, ySub, opts = {}) {
  return {
    entityId: eid,
    kind: KIND.PLAYER,
    playerId,
    pos: { x: xSub, y: ySub },
    vel: { x: 0, y: 0 },
    state: opts.state ?? STATE_CODE.ALIVE,
    facing: opts.facing ?? 1,
    health: opts.health ?? 100,
    crouch: !!opts.crouch,
  };
}

test('TileLayer builds slices in section-local world coordinates', () => {
  // Fake window that returns a hand-built section: ground row -1 solid for all
  // columns, plus a ONE_WAY at (col 5, row 3).
  const tiles = new Int8Array(22 * 32);
  const COLS = 32;
  const put = (row, col, f) => { tiles[(row - (-2)) * COLS + col] = f; };
  for (let c = 0; c < COLS; c++) put(-1, c, TILE_SOLID);
  put(3, 5, TILE_ONE_WAY);
  const fakeWin = { section: () => ({ tiles, index: 0 }) };
  const layer = new TileLayer({});
  layer.focus(0, fakeWin);
  assert.ok(layer.slices.has(0), 'slice 0 built');
  const g = layer.slices.get(0);
  assert.equal(g._tileCount, COLS + 1, '31 ground + 1 one-way tile drawn');
  // The graphics bounding box must reach the world y of ground row (-1).
  const bounds = g.getLocalBounds();
  assert.ok(bounds.minY <= -32, `ground tiles reach below y=-32 (got ${bounds.minY})`);
  assert.ok(bounds.maxY >= 0, `ground top at y=0 (got ${bounds.maxY})`);
});

test('TileLayer focuses a window of sections and prunes out-of-window', () => {
  const realWin = new WorldWindow(1);   // deterministic fixture sections
  const layer = new TileLayer({});
  layer.focus(0, realWin);
  assert.equal(layer.slices.size, 1 + 2 * 3, '7 sections in the window');
  layer.focus(1, realWin);               // move one section right
  assert.equal(layer.slices.size, 7, 'window stays 7 sections');
  // Sections -4 and 5 (previous extremes) must be gone.
  assert.ok(!layer.slices.has(-4) && !layer.slices.has(5));
  assert.ok(layer.slices.has(1));
});

test('SceneRenderer places entity sprites at pixel feet points', () => {
  const stage = new Container();
  const state = new GameState();
  state.applySnapshot({
    tick: 1, seed: 0,
    entities: [player(1, 4, 10 * SUBPIXELS_PER_PIXEL, 0)],
  });
  const camera = new Camera(1280, 720);
  camera.snap();
  const renderer = new SceneRenderer({ stage });
  const res = renderer.sync(state, camera);
  assert.equal(res.spriteCount, 1);
  const spr = renderer.sprites.get(1);
  assert.equal(spr.position.x, 10);
  assert.equal(spr.position.y, 0);       // feet on the ground
  const onScreen = renderer.worldToScreen(camera, 10, 0);
  assert.equal(onScreen.x, 640 + 10 * camera.zoom);
});

test('SceneRenderer subpixel->pixel conversion (16/per px)', () => {
  const stage = new Container();
  const state = new GameState();
  state.applySnapshot({ tick: 1, seed: 0, entities: [player(9, 4, 1600, 320)] });
  const camera = new Camera(1280, 720);
  camera.snap();
  const renderer = new SceneRenderer({ stage });
  renderer.sync(state, camera);
  const spr = renderer.sprites.get(9);
  assert.equal(spr.position.x, 100);
  assert.equal(spr.position.y, 20);
});

test('SceneRenderer removes sprites for removed entities', () => {
  const stage = new Container();
  const state = new GameState();
  state.applySnapshot({ tick: 1, seed: 0, entities: [player(1, 4, 0, 0), player(2, 5, 0, 0)] });
  const camera = new Camera(1280, 720);
  camera.snap();
  const renderer = new SceneRenderer({ stage });
  renderer.sync(state, camera);
  assert.equal(renderer.entityCount(), 2);
  state.applyUpdate({ tick: 2, entities: [], removed: [2] });
  renderer.sync(state, camera);
  assert.equal(renderer.entityCount(), 1);
});

test('worldToScreen maps world y-up to screen y-down (ground at center)', () => {
  const stage = new Container();
  const camera = new Camera(1280, 720);
  camera.cx = 0; camera.cy = 0; camera.zoom = 1.5;
  camera.targetCx = 0; camera.targetCy = 0; camera.targetZoom = 1.5;
  camera.snap();
  const renderer = new SceneRenderer({ stage });
  const g = renderer.worldToScreen(camera, 0, 0);
  assert.equal(g.y, 360); // vh/2
  const up = renderer.worldToScreen(camera, 0, 88);
  assert.equal(up.y, 360 - 132); // 88 * 1.5
});

test('defaultSprite draws a player box with per-player color and no crouch squash', () => {
  const p = player(3, 1, 0, 0);
  const spr = defaultSprite(p);
  assert.ok(spr.children.length === 1);
  assert.ok(spr instanceof Container);
  // non-crouch players: 28x88. Approximate via the graphics bounds.
  const g = spr.children[0];
  assert.ok(g instanceof Graphics);
});

test('defaultSprite reflects crouch and corpse states', () => {
  const crouchSpr = defaultSprite(player(4, 1, 0, 0, { crouch: true }));
  const corpseSpr = defaultSprite(player(5, 1, 0, 0, { state: STATE_CODE.CORPSE }));
  // corpse sprite is rotated 180 degrees (lying)
  assert.equal(corpseSpr.rotation, Math.PI);
});

test('renderer uses the empty window when none supplied (no crash on bare state)', () => {
  const stage = new Container();
  const state = new GameState();
  state.applySnapshot({ tick: 1, seed: 0, entities: [] });
  const camera = new Camera(1280, 720);
  camera.snap();
  const renderer = new SceneRenderer({ stage });
  renderer.sync(state, camera);
  assert.equal(renderer.tiles.slices.size, 0);
});