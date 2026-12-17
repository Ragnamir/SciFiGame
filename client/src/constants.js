/**
 * Client-side mirror of the server constants the renderer, camera and HUD
 * depend on.  Kept in one place so a cross-check test can diff them against
 * `protocol/game_constants.json` (see test/constants.test.mjs).
 */

export const PROTOCOL_VERSION = 1;

export const TICK_HZ = 30;
export const SUBPIXELS_PER_PIXEL = 16;
export const WORLD_PX_PER_SUB = 1 / SUBPIXELS_PER_PIXEL;

export const PLAYER_HITBOX_WIDTH = 28;
export const PLAYER_HITBOX_STANDING = 88;
export const PLAYER_HITBOX_CROUCH = 44;

export const TILE_PX = 32;
export const SECTION_SIZE_PX = 1024;
export const SECTION_TILES = SECTION_SIZE_PX / TILE_PX; // 32
export const WORLD_HEIGHT_TILES = 20;
export const GROUND_Y = 0;

export const SECTION_MIN_ROW = -2;
export const SECTION_MAX_ROW = WORLD_HEIGHT_TILES - 1; // 19

export const MAX_PLAYERS = 4;

// --- Tile flags (Section) ------------------------------------------------
export const TILE_AIR = 0;
export const TILE_SOLID = 1;
export const TILE_ONE_WAY = 2;
export const TILE_BREAKABLE = 3;
export const TILE_RIPPABLE = 4;

// --- EntityStateCode ------------------------------------------------------
export const STATE_ALIVE = 0;
export const STATE_VAULT = 1;
export const STATE_DOWNED = 2;
export const STATE_CORPSE = 3;

// --- EntityKind -----------------------------------------------------------
export const KIND_PLAYER = 1;
export const KIND_PROP = 2;
export const KIND_PROJECTILE = 3;
export const KIND_ENEMY = 4;
export const KIND_PARTICLE = 5;

// --- PlayerInput.buttons (mirrors Simulation.Buttons) --------------------
export const BUTTON_JUMP = 1;
export const BUTTON_FIRE = 2;
export const BUTTON_ALT_FIRE = 4;
export const BUTTON_CROUCH = 8;

// --- Camera (Stage 9 accepted values) -------------------------------------
export const ZOOM_BASE = 1.5; // zoom_base_permille = 1500
export const CAMERA_SMOOTH_LAMBDA = 0.12; // ~8Hz critical-damped-ish smoothing
export const AIM_OFFSET_MAX_FRACTION_X = 0.18; // aim pull limited to 18% of half-width
export const AIM_OFFSET_MAX_FRACTION_Y = 0.12; // 12% of half-height
export const CAMERA_EDGE_CLAMP_FRACTION = 0.10; // keep 10% screen breathing room

// --- Coordinate system ----------------------------------------------------
/** World y grows up; the renderer uses these to flip to Pixi screen space. */
export const SUB = SUBPIXELS_PER_PIXEL;

export const WORLD_GRAVITY_PX = 1800;

// --- Navigation (Section/World) -------------------------------------------
export const NAV_GAP_TILES = 4;
export const NAV_JUMP_TILES = 3;
export const NAV_CLIMB_TILES = 2;
export const SWARM_HEADROOM_TILES = 1;
export const STAND_HEADROOM_TILES = 3;
export const COVER_STD_PX = 128;
export const VAULT_MAX_LIP_PX = 48;
export const PREGENERATION_DEPTH = 3;

export const GROUND_ROW = -1;
export const MIN_ROW = -2;
export const MAX_ROW = WORLD_HEIGHT_TILES - 1;
export const MAX_SURFACES = 6;
export const ZONE_COL0 = 11;
export const ZONE_COL1 = 21;

// --- Audio mix (Stage 10.5) ----------------------------------------------
// Mirror of the `audio` block in protocol/game_constants.json, itself mirrored
// by GameConstants.java.  All tuning is data: audio.js reads these numbers and
// never hard-codes a gain, cooldown or attenuation curve.  Permille is /1000.
export const AUDIO_MASTER_GAIN_PERMILLE = 900;
export const AUDIO_SFX_GAIN_PERMILLE = 1000;
export const AUDIO_UI_GAIN_PERMILLE = 900;
export const AUDIO_MUSIC_GAIN_PERMILLE = 800;
export const AUDIO_VOICE_CAP = 16;
export const AUDIO_SHOT_FIRED_COOLDOWN_TICKS = 4;
export const AUDIO_MELEE_HIT_COOLDOWN_TICKS = 6;
export const AUDIO_FULL_DIST_PX = 100;
export const AUDIO_MAX_DIST_PX = 1200;
export const AUDIO_PAN_MAX_PX = 800;

/** Permille (0..1000) -> linear gain (0..1). */
export function permille(v) {
  return v / 1000;
}

/** Java-style Math.floorMod. */
export function floorMod(a, b) {
  const r = a % b;
  return r < 0 ? r + b : r;
}

/** Java-style Math.floorDiv (floor division for possibly-negative ints). */
export function floorDiv(a, b) {
  return Math.floor(a / b);
}