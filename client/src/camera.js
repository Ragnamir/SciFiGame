/**
 * Stage 9 team camera.
 *
 * Decisions that close the open TBDs:
 *
 * TBD-2 (3-4 players cannot fit in frame): automatic zoom-out with a hard
 * floor.  When the living players' bounding box stops fitting at the base
 * zoom, the camera zooms out towards `CAMERA_ZOOM_MIN` so the whole team stays
 * in frame as long as the floor allows.  If even at the floor the spread is
 * wider than the viewport, the camera stays on the team centroid (so the
 * majority stays visible) and the HUD shows off-screen markers for the
 * stragglers — "some players leave the view" is an accepted, signposted case,
 * never a hidden teleport.
 *
 * TBD-1 (players who fall behind the team camera): no hidden teleport — the
 * lagging local player is walked back into frame by a client-side catch-up
 * input (an automated "move foreward" assist) that gates off once the player
 * is back inside the follow margin.  The server never teleports, so the
 * assist only ever feeds legal inputs.  Downed/corpse players never boost.
 */

import {
  SUBPIXELS_PER_PIXEL,
  TILE_PX,
  SECTION_SIZE_PX,
  SECTION_TILES,
  floorDiv,
  AIM_OFFSET_MAX_FRACTION_X,
  AIM_OFFSET_MAX_FRACTION_Y,
} from './constants.js';

// Base zoom-out floor (TBD-2 reserves zoom-out, capped here).
export const CAMERA_ZOOM_BASE = 1.5;
export const CAMERA_ZOOM_MIN = 1.0;
// The ground line sits at this fraction of the viewport height when nothing
// pulls the camera up (a climbing player or a wider team does).
export const GROUND_SCREEN_FRACTION = 0.9;
// How far past the viewport edge a player may be before the catch-up assist
// starts pressing foreward. World pixels.
export const CATCHUP_MARGIN_PX = 96;
// Once the player is closer than this to the viewport edge the assist stops.
export const CATCHUP_RELEASE_PX = 160;
// Smoothing per real second (frame-rate independent), 0..1-ish.
export const CAMERA_LERP = 6.0;
export const ZOOM_LERP = 3.0;

const TILE_SUB = TILE_PX * SUBPIXELS_PER_PIXEL;

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);

/**
 * Convert inherited subpixel positions to world pixels.  The wire carries
 * feet positions in 1/16 px, with y growing up.
 */
export function subToPx(v) {
  return v / SUBPIXELS_PER_PIXEL;
}

/**
 * The camera is a viewport center (cx, cy) in world pixels plus a zoom.
 * Screen mapping: sx = (wx - cx)*zoom + vw/2, sy = vh/2 - (wy - cy)*zoom,
 * so world y grows up and screen y grows down.
 */
export class Camera {
  constructor(vw = 1280, vh = 720) {
    this.vw = vw;
    this.vh = vh;
    this.cx = 0;
    this.cy = 0;
    this.zoom = CAMERA_ZOOM_BASE;
    this.targetCx = 0;
    this.targetCy = 0;
    this.targetZoom = CAMERA_ZOOM_BASE;
  }

  resize(vw, vh) {
    this.vw = vw;
    this.vh = vh;
  }

  worldToScreen(wx, wy) {
    return {
      x: (wx - this.cx) * this.zoom + this.vw / 2,
      y: this.vh / 2 - (wy - this.cy) * this.zoom,
    };
  }

  /** World-space width/height currently visible. */
  viewWorld() {
    return { w: this.vw / this.zoom, h: this.vh / this.zoom };
  }

  /** Snap a partial-world-position camera straight to its target. */
  snap() {
    this.cx = this.targetCx;
    this.cy = this.targetCy;
    this.zoom = this.targetZoom;
  }

  /** Frame-rate independent smooth step toward the targets. */
  lerp(dt) {
    const k = 1 - Math.exp(-CAMERA_LERP * dt);
    this.cx += (this.targetCx - this.cx) * k;
    this.cy += (this.targetCy - this.cy) * k;
    const kz = 1 - Math.exp(-ZOOM_LERP * dt);
    this.zoom += (this.targetZoom - this.zoom) * kz;
  }
}

/**
 * Pure target-planning function (unit-tested without a browser).  Given the
 * living player feet positions (world px) plus viewport and world bounds,
 * returns `{ cx, cy, zoom }` the camera should ease toward.
 *
 * `worldMinX/worldMaxX` clamp the horizontal center to the loaded world, so
 * the view never shows un-generated void.  `groundY` is the ground line y.
 */
export function planCameraTarget(players, vw, vh, opts = {}) {
  const baseZoom = opts.baseZoom ?? CAMERA_ZOOM_BASE;
  const minZoom = opts.minZoom ?? CAMERA_ZOOM_MIN;
  const groundY = opts.groundY ?? 0;
  const worldMinX = opts.worldMinX ?? -Infinity;
  const worldMaxX = opts.worldMaxX ?? Infinity;

  if (players.length === 0) {
    return { cx: 0, cy: groundY, zoom: baseZoom };
  }

  const feetXs = players.map((p) => p.x);
  const feetYs = players.map((p) => p.y);
  const minX = Math.min(...feetXs);
  const maxX = Math.max(...feetXs);
  const minY = Math.min(...feetYs);
  const maxY = Math.max(...feetYs);
  const spanX = maxX - minX;
  const spanY = maxY - minY;

  // Zooms satisfy both constraints at once, so we need the *smaller* of the
  // two fit factors (the one that limits) — never the larger.
  const fitX = vw / (spanX + CATCHUP_MARGIN_PX * 2);
  const fitY = vh / (spanY + 320);
  const zoom = clamp(Math.min(fitX, fitY), minZoom, baseZoom);
  const fw = vw / zoom;
  const fh = vh / zoom;

  // Horizontal: centre between the furthest players.
  const targetCx0 = (minX + maxX) / 2;

  // Vertical: park the ground line at GROUND_SCREEN_FRACTION of the viewport
  // height, unless keeping every body (feet to head) inside the frame pulls
  // the centre elsewhere (a climbing player or a spread-out team).
  const idealCy = groundY + vh * (GROUND_SCREEN_FRACTION - 0.5) / zoom;
  const teamBot = minY;
  const teamTop = maxY + 88;
  const lo = teamTop - fh / 2 + 8;   // head stays below the top edge
  const hi = teamBot + fh / 2 - 8;   // feet stay above the bottom edge
  let targetCy;
  if (lo > hi) {
    targetCy = (lo + hi) / 2;        // team taller than the view: centre
  } else {
    targetCy = clamp(idealCy, lo, hi);
  }

  // Horizontal clamp to the loaded world so we never look at un-generated void.
  const minCx = worldMinX + fw / 2;
  const maxCx = worldMaxX - fw / 2;
  const cx = clamp(targetCx0, Math.min(minCx, maxCx), Math.max(minCx, maxCx));

  // Stage 9 "smoothed offset toward the averaged attack direction": shift the
  // centre toward the team's average aim vector, capped to fractions of the
  // half-viewport, then re-clamp so the shift never exposes un-generated void.
  const aimX = opts.aimX ?? 0;
  const aimY = opts.aimY ?? 0;
  const aimLen = Math.hypot(aimX, aimY);
  let shiftCx = 0;
  let shiftCy = 0;
  if (aimLen > 0) {
    const maxShiftX = fw / 2 * AIM_OFFSET_MAX_FRACTION_X;
    const maxShiftY = fh / 2 * AIM_OFFSET_MAX_FRACTION_Y;
    shiftCx = (aimX / aimLen) * maxShiftX;
    shiftCy = (aimY / aimLen) * maxShiftY;
  }
  const loCx = Math.min(minCx, maxCx);
  const hiCx = Math.max(minCx, maxCx);
  return {
    cx: clamp(cx + shiftCx, loCx, hiCx),
    cy: targetCy + shiftCy,
    zoom,
  };
}

/**
 * Decide whether the local player needs the catch-up assist (TBD-1) and what
 * direction to nudge.  `viewLeft/viewRight` are world px of the visible
 * frame; returns `0` (no assist) or `1/-1` (push foreward/backward).
 */
export function catchUpDirection(playerPx, viewLeft, viewRight) {
  if (!playerPx) return 0;
  if (playerPx < viewLeft - CATCHUP_MARGIN_PX) return 1;
  if (playerPx > viewRight + CATCHUP_MARGIN_PX) return -1;
  if (playerPx < viewLeft) return 1;             // just off, nudge in
  if (playerPx > viewRight) return -1;
  return 0;
}

/** World bounds helpers for the HUD minimap & sanity checks. */
export function sectionIndexForWorldX(x, tilePx = TILE_PX, sectionTiles = SECTION_TILES) {
  return floorDiv(x, tilePx * sectionTiles);
}

export function worldMinXForSection(first) {
  return first * SECTION_SIZE_PX;
}

export function worldMaxXForSection(last) {
  return (last + 1) * SECTION_SIZE_PX;
}

export { TILE_SUB };

export default { Camera, planCameraTarget, catchUpDirection };