/**
 * PixiJS world renderer.  Owns the container hierarchy and reconciles it from
 * camera + GameState each frame.  Pure enough to run in Node with a stub
 * stage (Graphics/Container are framework-origin but DOM-less), so the visual
 * contract (tile rects, entity positions, HUD bars) is unit-tested without a
 * browser.
 *
 * Coordinate rules (mirror Section.java):
 * - A tile at row r occupies world y in [r*32, (r+1)*32]; ground (row -1)
 *   spans [-32, 0), so the contract surface y=0 is its top.
 * - Entity pos is the feet point; child containers are drawn in world-up
 *   local coords (y=0 at the feet, positive y up). The world container's
 *   negative Y scale handles the flip to Pixi screen space.
 */

import { Container, Graphics } from 'pixi.js';
import {
  TILE_AIR, TILE_SOLID, TILE_ONE_WAY, TILE_BREAKABLE, TILE_RIPPABLE,
  TILE_PX, KIND_PLAYER, KIND_PROP, KIND_PROJECTILE, KIND_ENEMY, KIND_PARTICLE,
  STATE_CORPSE, SECTION_SIZE_PX,
} from './constants.js';
import { sectionIndexForWorldX, subToPx } from './camera.js';

// Day/cave palette, mirrored from assets/fallback/tiles/palette.json so tests do not
// depend on the file (main.js can override after loading the real palette).
export const DEFAULT_TILE_COLORS = {
  [TILE_SOLID]: 0x5a5e78,       // cave mid
  [TILE_ONE_WAY]: 0x8a8fa8,     // cave light (semi)
  [TILE_BREAKABLE]: 0x4a4e66,   // cave shadow
  [TILE_RIPPABLE]: 0x6e6a4a,    // cave accent-lite
};

export const PLAYER_COLORS = [0x60e0ff, 0xc08aff, 0xb8c46a, 0xff9a7a];
export const ENEMY_COLOR = 0xff6a3a;
export const PROP_COLOR = 0x9a8a6a;
export const PROJECTILE_COLORS = [0xffd86a, 0x7af0c0, 0xff9a7a, 0xd0d0d0, 0x7ac0ff];
export const PARTICLE_COLORS = [0xff5050, 0xffd86a, 0x9a8a6a];

/** section -> reusable Graphics for the slice of world geometry. */
export class TileLayer {
  constructor(opts = {}) {
    this.colors = opts.colors ?? DEFAULT_TILE_COLORS;
    this.windowDepth = opts.windowDepth ?? 3;
    this.slices = new Map();   // sectionIndex -> Graphics
    this.container = new Container();
    this.drawnTiles = 0;
    this.lastFocus = null;
  }

  /** Rebuild only the slices that moved into the camera window. */
  focus(sectionIndex, worldWindow) {
    if (sectionIndex === this.lastFocus) return this; // idempotent
    const first = sectionIndex - this.windowDepth;
    const last = sectionIndex + this.windowDepth;
    // drop slices beyond the new window
    for (const [k, gfx] of this.slices) {
      if (k < first || k > last) {
        this.container.removeChild(gfx);
        this.slices.delete(k);
      }
    }
    this.drawnTiles = 0;
    for (let i = first; i <= last; i++) {
      let gfx = this.slices.get(i);
      if (!gfx) {
        gfx = this._buildSlice(worldWindow.section(i).tiles);
        if (gfx._tileCount === 0) continue; // empty section (no real world)
        gfx.position.set(i * SECTION_SIZE_PX, 0);
        this.slices.set(i, gfx);
        this.container.addChild(gfx);
      }
      this.drawnTiles += gfx._tileCount;
    }
    this.lastFocus = sectionIndex;
    return this;
  }

  /**
   * Draw one section's tiles in section-local world px (y-up, row r occupies
   * y in [r*32, (r+1)*32], ground row -1 spans [-32, 0)).  The container is
   * positioned at the section origin by focus().
   */
  _buildSlice(tiles) {
    const gfx = new Graphics();
    const cols = 32; // SECTION_TILES
    let row = -2;    // SECTION_MIN_ROW
    let off = 0;
    let count = 0;
    while (off < tiles.length) {
      for (let col = 0; col < cols; col++, off++) {
        const flag = tiles[off];
        if (flag === TILE_AIR) continue;
        const color = this.colors[flag];
        if (color == null) continue;
        gfx.rect(col * TILE_PX, row * TILE_PX, TILE_PX, TILE_PX).fill({ color });
        count++;
      }
      row++;
    }
    gfx._tileCount = count;
    return gfx;
  }
}

/** Simple deterministic entity visuals keyed by entity kind. */
export function defaultSprite(entity) {
  const c = new Container();
  const g = new Graphics();
  switch (entity.kind) {
    case KIND_PLAYER: {
      const colr = PLAYER_COLORS[(entity.playerId ?? 0) % PLAYER_COLORS.length];
      const h = entity.crouch ? 44 : 88;
      g.rect(-14, 0, 28, h).fill({ color: colr });
      g.circle(0, h + 8, 8).fill({ color: colr }); // head
      // name plate
      if (entity.name) g.roundRect(-20, h + 18, 40, 10, 2).fill({ color: 0x102030 });
      break;
    }
    case KIND_ENEMY:
      g.poly([0, 0, 10, 4, 0, 8, -10, 4]).fill({ color: ENEMY_COLOR });
      break;
    case KIND_PROP:
      g.roundRect(-16, -16, 32, 16, 3).fill({ color: PROP_COLOR });
      break;
    case KIND_PROJECTILE:
      g.circle(0, 0, 4).fill({ color: PROJECTILE_COLORS[entity.projectileType ?? 0] ?? PROJECTILE_COLORS[0] });
      break;
    case KIND_PARTICLE:
      g.rect(-2, -2, 4, 4).fill({ color: PARTICLE_COLORS[entity.particleType ?? 0] ?? PARTICLE_COLORS[0] });
      break;
    default:
      g.rect(-4, 0, 8, 8).fill({ color: 0xffffff });
  }
  if (entity.state === STATE_CORPSE) c.rotation = Math.PI; // lying
  c.addChild(g);
  return c;
}

export class SceneRenderer {
  /**
   * @param opts.stage Pixi Container to attach to (or a stub)
   * @param opts.screen {width,height} viewport in CSS px
   * @param opts.tiles TileLayer (required for world rendering)
   * @param opts.spriteProvider entity -> Pixi Container (default defaultSprite)
   */
  constructor(opts = {}) {
    this.stage = opts.stage || new Container();
    this.screen = { width: opts.width ?? 1280, height: opts.height ?? 720 };
    this.world = new Container();      // camera-moved; y-up local coords
    this.hudRoot = new Container();    // unmoved, screen-space
    this.background = new Container();
    this.stage.addChild(this.background);
    this.stage.addChild(this.world);
    this.stage.addChild(this.hudRoot);
    this.tiles = opts.tiles || new TileLayer({});
    this.world.addChild(this.tiles.container);
    this.spriteProvider = opts.spriteProvider || defaultSprite;
    this.sprites = new Map();          // entityId -> Container
    this.backgroundTint = 0x0d1117;
    this.worldMinX = -Infinity;
    this.worldMaxX = Infinity;
  }

  resize(width, height) {
    this.screen.width = width;
    this.screen.height = height;
  }

  setWorldBounds(minX, maxX) {
    this.worldMinX = minX;
    this.worldMaxX = maxX;
  }

  /** Apply the camera as a container transform (world-up -> screen-down). */
  applyCamera(camera) {
    const z = camera.zoom;
    this.world.scale.set(z, -z);
    this.world.position.set(this.screen.width / 2 - camera.cx * z,
      this.screen.height / 2 + camera.cy * z);
  }

  /** Convenience screen projection used by HUD and tests (world px). */
  worldToScreen(camera, wx, wy) {
    return {
      x: (wx - camera.cx) * camera.zoom + this.screen.width / 2,
      y: this.screen.height / 2 - (wy - camera.cy) * camera.zoom,
    };
  }

  /**
   * Reconcile entity sprites with the state and focus the tile window.
   * `worldWindow` is a WorldWindow used to generate the tile slices around the
   * camera; pass one to render terrain.  Server positions are subpixels; the
   * sprites are placed at their pixel feet points.
   */
  sync(state, camera, worldWindow = _emptyWindow) {
    this.applyCamera(camera);
    if (state.world) {
      this.setWorldBounds(state.world.minX ?? -Infinity, state.world.maxX ?? Infinity);
    }
    const section = sectionIndexForWorldX(camera.cx);
    this.tiles.focus(section, worldWindow);

    const seen = new Set();
    const screen = new Map();
    for (const [, e] of state.entities) {
      seen.add(e.entityId);
      let spr = this.sprites.get(e.entityId);
      if (!spr) {
        spr = this.spriteProvider(e);
        this.sprites.set(e.entityId, spr);
        this.world.addChild(spr);
      }
      const px = e.pos ? { x: subToPx(e.pos.x), y: subToPx(e.pos.y) } : { x: 0, y: 0 };
      spr.position.set(px.x, px.y);
      screen.set(e.entityId, this.worldToScreen(camera, px.x, px.y));
    }
    for (const [id, spr] of this.sprites) {
      if (!seen.has(id)) {
        this.world.removeChild(spr);
        this.sprites.delete(id);
      }
    }
    return { screen, tiles: this.tiles.drawnTiles, spriteCount: this.sprites.size };
  }

  entityCount() {
    return this.sprites.size;
  }
}

const _emptyWindow = { section: () => ({ tiles: new Uint8Array(0) }) };

export default { SceneRenderer, TileLayer, defaultSprite, DEFAULT_TILE_COLORS, PLAYER_COLORS };