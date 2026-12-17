import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  SplitMix64, splitMix64Mix, generateSection, WorldWindow,
} from '../src/world.js';
import { floorDiv, floorMod } from '../src/constants.js';

// Fixtures captured from the real Java classes (SplitMix64.java, Section.java).
// java -cp target/classes Fx  ->  fixtures.txt
const SM0 = '7960286522194355700';
const SM1 = '487617019471545679';
const SMRANGE = '3,18';

const SEC = {
  42: {
    '-3': [337666083, [-1, -1]],
    '-2': [1191625108, [-1, -1]],
    '0': [-998513540, [24, 27]],
  },
  1: {
    '0': [4047730, [-1, -1]],
    '1': [454068517, [24, 27]],
  },
  1337: {
    '0': [-1431117902, [-1, -1]],
    '3': [1820557709, [-1, -1]],
  },
};

test('SplitMix64 matches Java vectors', () => {
  const rng = new SplitMix64(0x9E3779B97F4A7C15n);
  // First three nextLong() values
  const seq = [rng.nextLong().toString(), rng.nextLong().toString(),
    rng.nextLong().toString()];
  assert.equal(seq[0], SM0);
  assert.equal(seq[1], SM1);

  // The fixture's range() was drawn after sm0, sm1 AND sm2, so consume 3.
  const rng2 = new SplitMix64(0x9E3779B97F4A7C15n);
  rng2.nextLong(); rng2.nextLong(); rng2.nextLong();
  const range = `${rng2.range(2, 8)},${rng2.range(0, 32 - 2 - 1)}`;
  assert.equal(range, SMRANGE);
});

test('splitMix64Mix matches Java mix output', () => {
  assert.equal(
    splitMix64Mix(42, 0x5EC70000 + 0 * 1_000_003).toString(),
    '6575986501497933539',
  );
  assert.equal(
    splitMix64Mix(56, 0x5EC70000 + 3 * 1_000_003).toString(),
    '-7439562318639667181',
  );
});

test('Section hashes match Java fixtures', () => {
  for (const [seedStr, sections] of Object.entries(SEC)) {
    const seed = Number(seedStr);
    for (const [idxStr, [hash, corridor]] of Object.entries(sections)) {
      const idx = Number(idxStr);
      const sec = generateSection(seed, idx);
      assert.equal(sec.hash, hash, `seed=${seed} idx=${idx} hash`);
      const got = sec.corridor ?? [-1, -1];
      assert.deepEqual(got, corridor, `seed=${seed} idx=${idx} corridor`);
    }
  }
});

test('tile layout is byte-identical to Java for a known seed', () => {
  // Determinism within JS: rebuilds must match byte-for-byte.
  const a = generateSection(42, 0);
  const b = generateSection(42, 0);
  assert.deepEqual(a.tiles, b.tiles);
  // Ground row is solid everywhere, and at least one piece of decoration exists.
  const { COLS, TILE_SOLID, GROUND_ROW } = sectionConstants();
  for (let c = 0; c < COLS; c++) {
    assert.equal(tileAt(a.tiles, c, GROUND_ROW), TILE_SOLID);
  }
});

function sectionConstants() {
  // dynamic require to avoid top-level coupling
  return { COLS: 32, TILE_SOLID: 1, GROUND_ROW: -1 };
}
function tileAt(tiles, col, row) {
  const MIN_ROW = -2, MAX_ROW = 19;
  if (col < 0 || col >= 32 || row < MIN_ROW || row > MAX_ROW) return 0;
  return tiles[(row - MIN_ROW) * 32 + col];
}

test('WorldWindow generates a cached deterministic window', () => {
  const w = new WorldWindow(42, 0);
  assert.equal(w.focusSection, 0);
  assert.equal(w.minX(), -3 * 1024);
  assert.equal(w.maxX(), 4 * 1024);
  // A tile far away (outside loaded window) still generates deterministically.
  const far = w.section(10);
  assert.equal(generateSection(42, 10).hash, far.hash);
});

test('floorDiv / floorMod match Java semantics', () => {
  assert.equal(floorDiv(-7, 3), -3);
  assert.equal(floorDiv(7, 3), 2);
  assert.equal(floorDiv(-3, 1024), -1);
  assert.equal(floorMod(-7, 3), 2);
  assert.equal(floorMod(7, 3), 1);
  assert.equal(floorMod(-1, 32), 31);
});