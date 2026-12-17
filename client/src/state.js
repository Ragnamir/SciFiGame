/**
 * Client-side mirror of the simulation state.  Owns the entity map, the
 * current tick and the recent event log.  It is deliberately framework-free:
 * the renderer and the HUD both read from it, and the tests exercise it
 * without a browser.
 *
 * Kind values mirror the proto EntityKind enum.
 */
export const KIND = {
  PLAYER: 1,
  PROP: 2,
  PROJECTILE: 3,
  ENEMY: 4,
  PARTICLE: 5,
};

export const STATE_CODE = {
  ALIVE: 0,
  VAULT: 1,
  DOWNED: 2,
  CORPSE: 3,
};

export class GameState {
  constructor() {
    this.entities = new Map();   // entityId -> normalized EntityState
    this.players = new Map();    // playerId -> entityId (kind PLAYER)
    this.tick = 0;
    this.seed = 0;
    this.layoutHash = 0;
    this.world = null;           // WorldInfo (from Welcome)
    this.self = null;            // { playerId, config, wsUrl }
    this.events = [];            // most recent events (newest first), capped
    this.eventLog = [];
    this.maxEvents = 32;
  }

  /** Replace the whole entity world from a full snapshot payload. */
  applySnapshot(payload) {
    this.tick = payload.tick;
    this.seed = payload.seed == null ? this.seed : payload.seed;
    this.entities.clear();
    this.players.clear();
    for (const e of payload.entities || []) {
      this.upsert(e);
    }
  }

  /** Apply a delta update: upsert entities, drop the removed ids. */
  applyUpdate(payload) {
    this.tick = payload.tick;
    for (const e of payload.entities || []) {
      this.upsert(e);
    }
    for (const id of payload.removed || []) {
      this.remove(id);
    }
  }

  /** Record the frame metadata payloads the server sends. */
  applyWorldInfo(world, layoutHash) {
    this.world = world;
    if (layoutHash != null) this.layoutHash = layoutHash;
  }

  accumulateEvents(payload) {
    for (const ev of payload.events || []) {
      this.events.unshift(ev);
      this.eventLog.unshift(ev);
    }
    if (this.events.length > this.maxEvents) this.events.length = this.maxEvents;
    if (this.eventLog.length > 512) this.eventLog.length = 512;
  }

  upsert(e) {
    const prev = this.entities.get(e.entityId);
    const merged = { ...prev, ...e };
    // pos/vel objects are still normalized plain numbers
    if (e.pos) merged.pos = { x: e.pos.x, y: e.pos.y };
    if (e.vel) merged.vel = { x: e.vel.x, y: e.vel.y };
    this.entities.set(e.entityId, merged);
    if (e.kind === KIND.PLAYER && e.playerId !== 0) {
      this.players.set(e.playerId, e.entityId);
    }
    return merged;
  }

  remove(entityId) {
    const e = this.entities.get(entityId);
    this.entities.delete(entityId);
    if (e && e.kind === KIND.PLAYER && e.playerId) {
      this.players.delete(e.playerId);
    }
  }

  get(entityId) {
    return this.entities.get(entityId);
  }

  /** Living (not CORPSE) players in slot order, for camera/HUD. */
  livingPlayers() {
    const out = [];
    for (const playerId of this.players.keys()) {
      const e = this.entities.get(this.players.get(playerId));
      if (e && e.state !== STATE_CODE.CORPSE) out.push(e);
    }
    return out;
  }

  allPlayers() {
    const out = [];
    for (const playerId of this.players.keys()) {
      const e = this.entities.get(this.players.get(playerId));
      if (e) out.push(e);
    }
    return out;
  }

  selfEntity() {
    if (!this.self) return null;
    const entityId = this.players.get(this.self.playerId);
    return entityId == null ? null : this.entities.get(entityId);
  }
}

export default { GameState, KIND, STATE_CODE };