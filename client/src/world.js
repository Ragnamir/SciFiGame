/**
 * Deterministic world generation — a byte-for-byte JS port of the Java
 * `SplitMix64` and `Section.generate` so the client renders the identical
 * tile grid the server simulates, without asking the server to resend the
 * map.  The server never broadcasts the world again after Welcome; a client
 * that could not regenerate would draw a different world from the one it
 * plays in.
 *
 * Fixtures captured from the real classes (test/world.test.mjs) prove the
 * port matches: SplitMix64 vectors, per-seed/per-index section hashes and
 * corridor columns.
 */
import {
  SECTION_SIZE_PX, SECTION_TILES, SECTION_MIN_ROW, SECTION_MAX_ROW,
  TILE_SOLID, TILE_AIR, TILE_ONE_WAY, TILE_BREAKABLE, TILE_RIPPABLE,
  NAV_GAP_TILES, NAV_JUMP_TILES, NAV_CLIMB_TILES, SWARM_HEADROOM_TILES,
  COVER_STD_PX, TILE_PX, GROUND_ROW, MAX_SURFACES, ZONE_COL0, ZONE_COL1,
  PREGENERATION_DEPTH, floorMod,
} from './constants.js';

// SplitMix64 -----------------------------------------------------------------
export class SplitMix64 {
  constructor(seed) {
    this.state = BigInt(seed) & MASK64;
  }

  /** The raw 64-bit state, as the bit pattern Java's signed long holds. */
  nextLong() {
    let z = (this.state = (this.state + 0x9E3779B97F4A7C15n) & MASK64);
    z = ((z ^ (z >> 30n)) * 0xBF58476D1CE4E5B9n) & MASK64;
    z = ((z ^ (z >> 27n)) * 0x94D049BB133111EBn) & MASK64;
    return (z ^ (z >> 31n)) & MASK64;
  }

  /** Java `nextLong()`: the same bit pattern interpreted as a signed long. */
  nextLongSigned() {
    const u = this.nextLong();
    return u >= SIGN_BIT ? u - TWO64 : u;
  }

  /** Matches Java `(int) Math.floorMod(nextLong(), (long) bound)`. */
  nextInt(bound) {
    if (bound <= 0) return 0;
    const n = this.nextLongSigned();
    const b = BigInt(bound);
    const r = (n % b + b) % b;
    return Number(r);
  }

  nextBoolean() {
    return (this.nextLong() & 1n) === 0n;
  }

  range(minInclusive, maxExclusive) {
    return minInclusive + this.nextInt(Math.max(1, maxExclusive - minInclusive));
  }
}

const MASK64 = (1n << 64n) - 1n;
const TWO64 = 1n << 64n;
const SIGN_BIT = 1n << 63n;

/** Matches Java `SplitMix64.mix(seed, salt)` (signed long result). */
export function splitMix64Mix(seed, salt) {
  const rng = new SplitMix64(
    BigInt(seed) ^ (BigInt(salt) * 0x9E3779B97F4A7C15n) & MASK64);
  return rng.nextLongSigned();
}

const GENERATION_SALT = 0x5EC70000;
const GENERATION_PRIME = 1_000_003;

const ROWS = SECTION_MAX_ROW - SECTION_MIN_ROW + 1; // 22
const COLS = SECTION_TILES; // 32

const ZONE_CLEAR_COL0 = ZONE_COL0 - 1;
const ZONE_CLEAR_COL1 = ZONE_COL1 + 1;
const SEAM_COLS = 2;

/** JS port of Section.edgeKind. Returns null when no body can make it. */
export function edgeKind(span, rise, headroom) {
  if (span > NAV_GAP_TILES) return null;
  if (rise > NAV_JUMP_TILES) return null;
  if (headroom <= SWARM_HEADROOM_TILES) return 'SWARM_ONLY';
  if (span > 1) return rise > 0 ? 'JUMP' : 'NONE';
  if (rise <= 0) return 'NONE';
  return rise <= NAV_CLIMB_TILES ? 'CLIMB' : 'JUMP';
}

/** Mobility classes, matching Mobility.java `allows`. */
const MOBILITY = {
  HEAVY: new Set(['NONE', 'CLIMB']),
};

/** FNV-1a over tile flags, matching Section.digest. */
function digest(index, tiles) {
  let h = 0x811c9dc5 | 0;
  h = mix32(h, index);
  for (let i = 0; i < tiles.length; i++) {
    h = mix32(h, tiles[i]);
  }
  return h | 0;
}

/** Java-style 32-bit FNV mix (int overflow). */
function mix32(h, value) {
  h = (h ^ value) | 0;
  // multiply with signed 32-bit overflow
  return Math.imul(h, 0x01000193) | 0;
}

/**
 * One deterministic section. The generation process mirrors Section.java
 * exactly: three attempts, `decorate` uses the same rng draws (including the
 * corridor tracking inside roofedLane), and the heavy-route proof reduces to
 * plain ground if all attempts fail.
 *
 * Returns { index, tiles: Int8Array(ROWS*COLS) row-major, corridor, hash }.
 */
export function generateSection(seed, index) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const rng = new SplitMix64(splitMix64Mix(
      seed, GENERATION_SALT + index * GENERATION_PRIME + attempt));
    const tiles = new Int8Array(ROWS * COLS);
    const builder = { corridorCol0: -1, corridorCol1: -1 };
    ground(tiles);
    if (attempt < 2) decorate(tiles, rng, builder);
    if (heavyRouteIntact(tiles)) {
      return finishSection(index, tiles,
        builder.corridorCol0 >= 0 ? [builder.corridorCol0, builder.corridorCol1] : null);
    }
  }
  const tiles = new Int8Array(ROWS * COLS);
  ground(tiles);
  return finishSection(index, tiles, null);
}

function finishSection(index, tiles, corridor) {
  return { index, tiles, corridor, hash: digest(index, tiles) };
}

function at(tiles, col, row) {
  if (col < 0 || col >= COLS || row < SECTION_MIN_ROW || row > SECTION_MAX_ROW) return 0;
  return tiles[(row - SECTION_MIN_ROW) * COLS + col];
}

function set_(tiles, col, row, flag) {
  if (col < 0 || col >= COLS || row < SECTION_MIN_ROW || row > SECTION_MAX_ROW) return;
  tiles[(row - SECTION_MIN_ROW) * COLS + col] = flag;
}

function ground(tiles) {
  for (let col = 0; col < COLS; col++) set_(tiles, col, GROUND_ROW, TILE_SOLID);
}

function supports(tiles, col, row) {
  const t = at(tiles, col, row);
  return t === TILE_SOLID || t === TILE_ONE_WAY;
}

function solid(tiles, col, row) {
  const t = at(tiles, col, row);
  return t === TILE_SOLID || t === TILE_BREAKABLE || t === TILE_RIPPABLE;
}

function standable(tiles, col, level) {
  if (col < 0 || col >= COLS) return false;
  if (level < SECTION_MIN_ROW + 1 || level > SECTION_MAX_ROW) return false;
  return at(tiles, col, level) === TILE_AIR && supports(tiles, col, level - 1);
}

function headroom(tiles, col, level) {
  let open = 0;
  for (let row = level; row <= SECTION_MAX_ROW && open < MAX_SURFACES; row++) {
    if (solid(tiles, col, row)) break;
    open++;
  }
  return open;
}

function surfaces(tiles, col, out) {
  let count = 0;
  for (let level = SECTION_MIN_ROW + 1; level <= SECTION_MAX_ROW && count < out.length; level++) {
    if (standable(tiles, col, level)) out[count++] = level;
  }
  return count;
}

function floor_(tiles, col) {
  for (let level = SECTION_MIN_ROW + 1; level <= SECTION_MAX_ROW; level++) {
    if (standable(tiles, col, level)) return level;
  }
  return -Infinity;
}

const LEVELS = SECTION_MAX_ROW - (SECTION_MIN_ROW + 1) + 1; // 20

function reaches(tiles, fromCol, toCol) {
  const startLevel = floor_(tiles, fromCol);
  const goalLevel = floor_(tiles, toCol);
  if (startLevel === -Infinity || goalLevel === -Infinity) return false;
  const seen = new Uint8Array(COLS * LEVELS);
  const queue = new Int32Array(COLS * LEVELS);
  let head = 0;
  let tail = 0;
  const start = fromCol * LEVELS + (startLevel - (SECTION_MIN_ROW + 1));
  seen[start] = 1;
  queue[tail++] = start;
  const levels = new Int32Array(MAX_SURFACES);
  while (head < tail) {
    const node = queue[head++];
    const col = Math.floor(node / LEVELS);
    const level = (node % LEVELS) + (SECTION_MIN_ROW + 1);
    if (col === toCol) return true;
    for (const dir of [-1, 1]) {
      const nextCol = col + dir;
      if (nextCol < 0 || nextCol >= COLS) continue;
      const count = surfaces(tiles, nextCol, levels);
      for (let i = 0; i < count; i++) {
        const nextLevel = levels[i];
        const kind = edgeKind(1, nextLevel - level,
          Math.min(headroom(tiles, col, level), headroom(tiles, nextCol, nextLevel)));
        if (!MOBILITY.HEAVY.has(kind)) continue;
        const next = nextCol * LEVELS + (nextLevel - (SECTION_MIN_ROW + 1));
        if (seen[next]) continue;
        seen[next] = 1;
        queue[tail++] = next;
      }
    }
  }
  return false;
}

function heavyRouteIntact(tiles) {
  for (let zone = ZONE_COL0; zone <= ZONE_COL1; zone++) {
    if (!reaches(tiles, 0, zone) || !reaches(tiles, COLS - 1, zone)) return false;
  }
  return true;
}

function findCorridor(tiles) {
  let corridorCol0 = -1;
  let corridorCol1 = -1;
  for (let col = 0; col < COLS; col++) {
    if (at(tiles, col, GROUND_ROW + 2) === TILE_SOLID) {
      if (corridorCol0 < 0) corridorCol0 = col;
      corridorCol1 = col;
    }
  }
  return corridorCol0 >= 0 ? [corridorCol0, corridorCol1] : null;
}

function overlapsZone(col0, col1) {
  return col1 >= ZONE_CLEAR_COL0 && col0 <= ZONE_CLEAR_COL1;
}

function decorate(tiles, rng, builder) {
  const bands = [[SEAM_COLS, 8], [COLS - 1 - 8, COLS - 1 - SEAM_COLS]];
  const ledgeBand = rng.nextInt(bands.length);
  highLedge(tiles, bands[ledgeBand], rng);
  const other = bands[1 - ledgeBand];
  switch (rng.nextInt(6)) {
    case 0: pit(tiles, other, rng); break;
    case 1: roofedLane(tiles, other, rng, builder); break;
    case 2: step(tiles, other, rng); break;
    case 3: oneWayPlatform(tiles, other, rng); break;
    case 4: cover(tiles, other, rng); break;
    default: curb(tiles, other, rng); break;
  }
}

function cover(tiles, band, rng) {
  const height = COVER_STD_PX / TILE_PX;
  const width = 2;
  const col0 = rng.range(band[0] + 1, band[1] - width - 1);
  const col1 = col0 + width - 1;
  if (overlapsZone(col0 - 1, col1 + 1)) return;
  for (let col = col0; col <= col1; col++) {
    for (let row = GROUND_ROW + 1; row <= GROUND_ROW + height; row++) {
      set_(tiles, col, row, TILE_SOLID);
    }
  }
  for (let row = GROUND_ROW + 1; row <= GROUND_ROW + 2; row++) {
    set_(tiles, col0 - 1, row, TILE_SOLID);
    set_(tiles, col1 + 1, row, TILE_SOLID);
  }
}

function curb(tiles, band, rng) {
  const col0 = rng.range(band[0] + 1, band[1] - 4);
  const col1 = col0 + 3;
  if (overlapsZone(col0 - 1, col1 + 1)) return;
  for (let col = col0; col <= col1; col++) {
    set_(tiles, col, GROUND_ROW, TILE_AIR);
    set_(tiles, col, SECTION_MIN_ROW, TILE_SOLID);
  }
  set_(tiles, col0 - 1, GROUND_ROW + 1, TILE_SOLID);
  set_(tiles, col1 + 1, GROUND_ROW + 1, TILE_SOLID);
}

function pit(tiles, band, rng) {
  const col0 = rng.range(band[0], band[1] - 2);
  const col1 = Math.min(col0 + 2, band[1]);
  if (overlapsZone(col0, col1)) return;
  for (let col = col0; col <= col1; col++) {
    set_(tiles, col, GROUND_ROW, TILE_AIR);
    set_(tiles, col, SECTION_MIN_ROW, TILE_SOLID);
  }
}

function roofedLane(tiles, band, rng, builder) {
  const col0 = rng.range(band[0], band[1] - 3);
  const col1 = Math.min(col0 + 3, band[1]);
  if (overlapsZone(col0, col1)) return;
  for (let col = col0; col <= col1; col++) {
    set_(tiles, col, GROUND_ROW + 2, TILE_SOLID);
  }
  builder.corridorCol0 = col0;
  builder.corridorCol1 = col1;
}

function step(tiles, band, rng) {
  const col0 = rng.range(band[0], band[1] - 2);
  const col1 = Math.min(col0 + 1, band[1]);
  if (overlapsZone(col0, col1)) return;
  for (let col = col0; col <= col1; col++) {
    set_(tiles, col, GROUND_ROW + 1, TILE_SOLID);
  }
}

function oneWayPlatform(tiles, band, rng) {
  const col0 = rng.range(band[0], band[1] - 3);
  const col1 = Math.min(col0 + 2, band[1]);
  if (overlapsZone(col0, col1)) return;
  for (let col = col0; col <= col1; col++) {
    set_(tiles, col, GROUND_ROW + 3, TILE_ONE_WAY);
  }
}

function highLedge(tiles, band, rng) {
  const col0 = rng.range(band[0], band[1] - 2);
  const col1 = Math.min(col0 + 2, band[1]);
  if (overlapsZone(col0, col1)) return;
  for (let col = col0; col <= col1; col++) {
    set_(tiles, col, GROUND_ROW + 5, TILE_SOLID);
  }
}

/**
 * World window centred on a section index, mirroring World.focus().
 * Section[i] is generated deterministically on demand and cached; the window
 * keeps PREGENERATION_DEPTH sections each side.
 */
export class WorldWindow {
  constructor(seed, focusSection = 0) {
    this.seed = seed;
    this.cache = new Map();
    this.focus(focusSection);
  }

  section(index) {
    let s = this.cache.get(index);
    if (s === undefined) {
      s = generateSection(this.seed, index);
      this.cache.set(index, s);
    }
    return s;
  }

  focus(sectionIndex) {
    this.focusSection = sectionIndex;
    const first = sectionIndex - windowDepth;
    const last = sectionIndex + windowDepth;
    for (let i = first; i <= last; i++) this.section(i);
    // prune beyond the window
    for (const k of [...this.cache.keys()]) {
      if (k < first || k > last) this.cache.delete(k);
    }
  }

  tileAt(col, row) {
    const index = Math.floor(col / COLS);
    return at(this.section(index).tiles, floorMod(col, COLS), row);
  }

  solid(col, row) {
    const t = this.tileAt(col, row);
    return t === TILE_SOLID || t === TILE_BREAKABLE || t === TILE_RIPPABLE;
  }

  firstLoadedSection() { return this.focusSection - windowDepth; }
  lastLoadedSection() { return this.focusSection + windowDepth; }
  minX() { return this.firstLoadedSection() * SECTION_SIZE_PX; }
  maxX() { return (this.lastLoadedSection() + 1) * SECTION_SIZE_PX; }
}

const windowDepth = 3; // PREGENERATION_DEPTH

// Re-export constants consumed by the renderer
export { at as tileAt, ROWS, COLS };