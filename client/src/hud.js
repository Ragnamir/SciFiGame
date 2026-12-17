/**
 * Stage 9 HUD logic — framework-free and unit-testable.  Produces the data
 * the renderer draws (bars, roster, minimap, off-screen markers, toasts)
 * from the game state and camera; it never touches the DOM directly.
 *
 * Off-screen markers are the signposted answer to TBD-2: a player who cannot
 * fit in the frame gets an arrow at the viewport edge pointing toward them,
 * so being outside the view is never hidden.
 */

import { MAX_PLAYERS } from './constants.js';

export const EVENT_NAMES = {
  1: 'player joined',
  2: 'player left',
  3: 'world started',
  4: 'world stopped',
  5: 'player died',
  6: 'prop broken',
  7: 'shot fired',
  8: 'projectile impact',
  9: 'explosion',
  10: 'melee hit',
  11: 'enemy died',
};

export class Hud {
  constructor(opts = {}) {
    this.maxPlayers = opts.maxPlayers ?? MAX_PLAYERS;
    this.baseHealth = opts.baseHealth ?? 100;
    this.minimap = {
      w: opts.minimapW ?? 220,
      h: opts.minimapH ?? 56,
      worldTopY: opts.worldTopY ?? 640,   // positive world y of the map top
      worldBotY: opts.worldBotY ?? 0,
    };
    this.toasts = [];
    this.toastId = 0;
    this.maxToasts = opts.maxToasts ?? 4;
    this.toastLifetimeMs = opts.toastLifetimeMs ?? 5000;
    this.offscreenTtlMs = opts.offscreenTtlMs ?? 4000;
    this.selfPlayerId = null;
    this.now = opts.now ?? Date.now;
    /**
     * Preparation for the medic mechanic (Stage 9 "timers for the fallen"):
     * playerId -> first client tick the HUD saw them DOWNED.  Nothing consumes
     * this yet (revive is not implemented), but the roster already renders the
     * elapsed countdown so the future mechanic has a value to drive from.
     */
    this.downedSince = new Map();
  }

  setSelf(playerId) {
    this.selfPlayerId = playerId;
  }

  /**
   * Build the roster: one row per *player id*, in ascending id order, with
   * name (or label), health, alive/downed/corpse markers.
   */
  roster(state, nowMs = this.now()) {
    const rows = [];
    let idx = 0;
    for (const [playerId, entityId] of [...state.players].sort((a, b) => a[0] - b[0])) {
      idx += 1;
      const e = state.entities.get(entityId);
      if (!e) continue;
      const isMe = playerId === this.selfPlayerId;
      const downed = e.state === 2;
      // Track the moment a player fell so the medic timer has a start point.
      if (downed && !this.downedSince.has(playerId)) {
        this.downedSince.set(playerId, nowMs);
      } else if (!downed) {
        this.downedSince.delete(playerId);
      }
      const downedMs = downed ? nowMs - (this.downedSince.get(playerId) ?? nowMs) : 0;
      const row = {
        index: idx,
        playerId,
        isMe,
        name: e.name || `P${playerId}`,
        health: e.health ?? 0,
        maxHealth: this.baseHealth,
        state: e.state, // alive/vault/downed/corpse enum
        dead: e.state === 3,
        downed: e.state === 2,
        downedMs, // elapsed since first sight of DOWNED (medic-timer prep)
        healing: e.health > 0 && e.health < this.baseHealth,
      };
      rows.push(row);
    }
    return rows;
  }

  /** Health fraction (0..1) for the self bar. */
  selfHealth(state) {
    const me = state.selfEntity();
    if (!me) return 1;
    return Math.max(0, Math.min(1, (me.health ?? 0) / this.baseHealth));
  }

  /**
   * Weapon labels from the self CharacterConfig.  `config` is the decoded
   * JoinSessionResponse.CharacterConfig (camelCase from protobufjs).
   */
  weapons(config) {
    if (!config) return [];
    return [config.primary, config.secondary]
      .filter(Boolean)
      .map((w) => ({
        id: w.weaponId,
        name: w.displayName,
        twoHanded: !!w.twoHanded,
        auto: !!w.autoFire,
      }));
  }

  /**
   * Magazine readout for the self (Stage 9 "own magazine" display).  The
   * server exposes no ammo counter (weapons are delivery-type based and
   * unlimited refired on cooldown), so the HUD shows the equipped weapon
   * names plus their fire pattern — the part of the "magazine" the client
   * can truthfully render without inventing server values.
   */
  magazine(config) {
    return this.weapons(config).map((w) => ({
      name: w.name,
      auto: w.auto,
      twoHanded: w.twoHanded,
      label: `${w.name}${w.auto ? ' (auto)' : ''}`,
    }));
  }

  /** Seconds a player has been downed (medic-timer prep), or 0 when up. */
  downedElapsed(state, playerId, nowMs = this.now()) {
    const e = state.players.has(playerId) ? state.entities.get(state.players.get(playerId)) : null;
    if (!e || e.state !== 2) return 0;
    const since = this.downedSince.get(playerId) ?? nowMs;
    this.downedSince.set(playerId, since);
    return Math.max(0, nowMs - since) / 1000;
  }

  /**
   * Minimap geometry: project a world position (x, y up) into minimap pixel
   * space, given the visible world extent.  `view` is the world rect as
   * { left, right, top, bottom }.
   */
  minimapProject(worldX, worldY, view) {
    const { w, h } = this.minimap;
    const spanX = Math.max(1, view.right - view.left);
    const fx = (worldX - view.left) / spanX;
    // world y up -> minimap y down
    const fy = (view.top - worldY) / Math.max(1, view.top - view.bottom);
    return { x: fx * w, y: fy * h };
  }

  /**
   * Off-screen marker position as fractions of the viewport (TBD-2).  `player`
   * is a normalized entity; `camera` has cx, cy and zoom; `vw/vh` are the
   * viewport in CSS pixels.  The marker sits on the nearest edge where the
   * direction-to-player ray meets the screen rectangle.  Returns `null` when
   * the player is on-screen.
   */
  offscreenPosition(player, camera, vw, vh) {
    if (!camera) return null;
    const dx = player.pos.x - camera.cx;
    const dy = player.pos.y - camera.cy;
    const halfWSemi = (vw / camera.zoom) / 2;
    const halfHSemi = (vh / camera.zoom) / 2;
    if (Math.abs(dx) <= halfWSemi && Math.abs(dy) <= halfHSemi) return null; // on-screen
    const n = Math.max(Math.abs(dx), Math.abs(dy)); // scale so the ray hits a boundary
    const ex = dx / n;
    const ey = dy / n;
    // intersect with rect [-halfW..halfW] x [-halfH..halfH]:
    let t = Infinity;
    if (ex > 0) t = Math.min(t, halfWSemi / ex);
    if (ex < 0) t = Math.min(t, -halfWSemi / ex);
    if (ey > 0) t = Math.min(t, halfHSemi / ey);
    if (ey < 0) t = Math.min(t, -halfHSemi / ey);
    const bx = ex * t;
    const by = ey * t;
    // convert to fractions of the viewport, plus a small inset so the arrow
    // is fully visible.  World y grows up, so a positive by means the top of
    // the screen (the y fraction axis on screen grows down).
    const inset = 0.02;
    const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
    return {
      x: clamp01(0.5 + (bx / halfWSemi) * 0.5 + (bx > 0 ? inset : -inset)),
      y: clamp01(0.5 - (by / halfHSemi) * 0.5 + (by > 0 ? -inset : inset)),
      // screen-space angle (y down): the vertical world delta flips sign
      angle: Math.atan2(-by, bx),
      onEdge: true,
    };
  }

  /** Feed a server event; returns a toast descriptor or null. */
  consumeEvent(ev, state) {
    const name = EVENT_NAMES[ev.kind] || `event ${ev.kind}`;
    let text = name;
    if (ev.kind === 5) { // player died
      const e = state.entities.get(ev.entityId);
      text = e && e.playerId === this.selfPlayerId ? 'you were downed' : `player ${e?.playerId ?? ev.entityId} went down`;
    } else if (ev.kind === 1) {
      text = 'a player joined';
    } else if (ev.kind === 2) {
      text = 'a player left';
    } else if (ev.kind === 9) {
      text = 'explosion';
    } else if (ev.kind === 7) {
      text = null; // shots are too chatty for a toast
    } else if (ev.kind === 10) {
      text = null;
    }
    if (text == null) return null;
    const entry = { id: ++this.toastId, kind: ev.kind, text, bornAt: this.now() };
    this.toasts.unshift(entry);
    if (this.toasts.length > this.maxToasts) this.toasts.length = this.maxToasts;
    return entry;
  }

  /** Prune expired toasts; returns the remaining list (which may be the same array). */
  tickToasts(nowMs) {
    while (this.toasts.length && nowMs - this.toasts[this.toasts.length - 1].bornAt > this.toastLifetimeMs) {
      this.toasts.pop();
    }
    return this.toasts;
  }
}

export default { Hud, EVENT_NAMES };