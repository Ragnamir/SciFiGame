/**
 * Stage 10.5 audio bus.  Presentation only: it is a second consumer of the
 * already-decoded `EventBatch` stream (the HUD is the first), and it never
 * feeds the simulation, the input sampler or the wire protocol.
 *
 * - The `AudioContext` is created or resumed only from a user gesture; until
 *   then the bus is inert.  A missing/blocked `AudioContext` (headless client,
 *   server tests, autoplay policy) makes every call a no-op instead of an error.
 * - All tuning (master/category gains, voice cap, cooldowns, attenuation curve)
 *   is read from `constants.js`, which mirrors `protocol/game_constants.json`.
 *   No gain, cooldown or distance is hard-coded here.
 * - No Web Audio node is allocated per tick: nodes are built only when an event
 *   actually produces a sound, and a fixed voice cap with priority-based
 *   stealing bounds the mix.
 */

import {
  AUDIO_MASTER_GAIN_PERMILLE,
  AUDIO_SFX_GAIN_PERMILLE,
  AUDIO_UI_GAIN_PERMILLE,
  AUDIO_MUSIC_GAIN_PERMILLE,
  AUDIO_VOICE_CAP,
  AUDIO_SHOT_FIRED_COOLDOWN_TICKS,
  AUDIO_MELEE_HIT_COOLDOWN_TICKS,
  AUDIO_FULL_DIST_PX,
  AUDIO_MAX_DIST_PX,
  AUDIO_PAN_MAX_PX,
  SUBPIXELS_PER_PIXEL,
  permille,
} from './constants.js';

// GameEvent.kind -> sound id.  Mirrors `sounds.events` in
// game/content/assets.yaml; every kind 1..11 has an entry.  Kinds 1-4 are
// world/roster UI events with no position; 5-11 carry a world position.
export const EVENT_SOUND = {
  1: 'player_joined',
  2: 'player_left',
  3: 'world_started',
  4: 'world_stopped',
  5: 'player_died',
  6: 'prop_broken',
  7: 'shot_fired',
  8: 'projectile_impact',
  9: 'explosion',
  10: 'melee_hit',
  11: 'enemy_died',
};

// Kinds that carry a world position and are therefore panned/attenuated.
// Kinds 1-4 (join/leave/world start/stop) play centred.
export const POSITIONAL_KINDS = new Set([5, 6, 7, 8, 9, 10, 11]);

/**
 * Per-sound recipe: category bus, mixing priority (higher survives stealing)
 * and a procedural synthesis description.  The procedural form is the fallback
 * from assets.yaml (TBD-20); a formal `.wav` may replace it per id later.
 */
export const SOUNDS = {
  player_joined: { bus: 'ui', priority: 4, recipe: { type: 'tone', wave: 'sine', freq: 660, freqEnd: 880, dur: 0.12, gain: 0.5 } },
  player_left: { bus: 'ui', priority: 4, recipe: { type: 'tone', wave: 'sine', freq: 660, freqEnd: 440, dur: 0.12, gain: 0.5 } },
  world_started: { bus: 'ui', priority: 5, recipe: { type: 'tone', wave: 'triangle', freq: 440, freqEnd: 660, dur: 0.2, gain: 0.5 } },
  world_stopped: { bus: 'ui', priority: 5, recipe: { type: 'tone', wave: 'triangle', freq: 660, freqEnd: 330, dur: 0.2, gain: 0.5 } },
  player_died: { bus: 'sfx', priority: 5, recipe: { type: 'tone', wave: 'sawtooth', freq: 400, freqEnd: 80, dur: 0.5, gain: 0.7 } },
  prop_broken: { bus: 'sfx', priority: 2, recipe: { type: 'noise', dur: 0.12, filter: 1200, gain: 0.6 } },
  shot_fired: { bus: 'sfx', priority: 1, recipe: { type: 'tone', wave: 'square', freq: 880, freqEnd: 220, dur: 0.08, gain: 0.4 } },
  projectile_impact: { bus: 'sfx', priority: 2, recipe: { type: 'noise', dur: 0.08, filter: 2000, gain: 0.5 } },
  explosion: { bus: 'sfx', priority: 4, recipe: { type: 'noise', dur: 0.35, filter: 600, gain: 0.8 } },
  melee_hit: { bus: 'sfx', priority: 3, recipe: { type: 'noise', dur: 0.09, filter: 900, gain: 0.6 } },
  enemy_died: { bus: 'sfx', priority: 3, recipe: { type: 'tone', wave: 'sawtooth', freq: 300, freqEnd: 60, dur: 0.25, gain: 0.6 } },
};

/** Per-sound cooldown in ticks (0 = no cooldown).  Data, not a literal curve. */
export const SOUND_COOLDOWN_TICKS = {
  shot_fired: AUDIO_SHOT_FIRED_COOLDOWN_TICKS,
  melee_hit: AUDIO_MELEE_HIT_COOLDOWN_TICKS,
};

/** Linear distance attenuation: full gain within `fullPx`, silent at `maxPx`. */
export function attenuationGain(distancePx, fullPx = AUDIO_FULL_DIST_PX, maxPx = AUDIO_MAX_DIST_PX) {
  if (distancePx <= fullPx) return 1;
  if (distancePx >= maxPx) return 0;
  return 1 - (distancePx - fullPx) / (maxPx - fullPx);
}

/** Stereo pan in [-1, 1] from horizontal offset; saturates at `panMaxPx`. */
export function panValue(dxPx, panMaxPx = AUDIO_PAN_MAX_PX) {
  if (panMaxPx <= 0) return 0;
  const p = dxPx / panMaxPx;
  return p < -1 ? -1 : p > 1 ? 1 : p;
}

/**
 * Fixed-capacity voice pool with priority-based stealing.  Pure logic, so it
 * is unit-tested without a Web Audio context.  `acquire` returns the evicted
 * token (if any) so the caller can stop the replaced source.
 */
export class VoiceAllocator {
  constructor(cap = AUDIO_VOICE_CAP) {
    this.cap = cap;
    this.voices = [];
  }

  get size() {
    return this.voices.length;
  }

  acquire(priority, token) {
    if (this.voices.length < this.cap) {
      this.voices.push({ priority, token });
      return { accepted: true, evicted: null };
    }
    let lowest = 0;
    for (let i = 1; i < this.voices.length; i += 1) {
      if (this.voices[i].priority < this.voices[lowest].priority) lowest = i;
    }
    if (this.voices[lowest].priority < priority) {
      const evicted = this.voices[lowest].token;
      this.voices[lowest] = { priority, token };
      return { accepted: true, evicted };
    }
    return { accepted: false, evicted: null };
  }

  release(token) {
    const i = this.voices.findIndex((v) => v.token === token);
    if (i >= 0) this.voices.splice(i, 1);
  }
}

/**
 * The audio bus.  Construct once per session; call `unlock()` from a user
 * gesture (the join-button click), then `consumeEvents()` per decoded batch.
 */
export class AudioBus {
  constructor(opts = {}) {
    this.ctx = null;
    this.unlocked = false;
    this.muted = false;
    this.master = null;
    this.buses = {};
    this.allocator = new VoiceAllocator(AUDIO_VOICE_CAP);
    this.lastPlayedTick = {};
    this._voiceToken = 0;
    // Injectable for tests; otherwise the browser global is used lazily.
    this._ContextCtor = opts.AudioContext
      || (typeof globalThis !== 'undefined' && globalThis.AudioContext)
      || null;
    this._noiseBuffer = null;
  }

  /** True when a usable context exists and the bus is unmuted. */
  get active() {
    return this.unlocked && !this.muted && this.ctx != null;
  }

  /**
   * Create/resume the `AudioContext`.  Must be called from a user gesture.
   * A missing or blocked context leaves the bus inert (no throw).
   */
  unlock() {
    if (this.unlocked) {
      if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume?.();
      return this.active;
    }
    if (!this._ContextCtor) return false;
    try {
      this.ctx = new this._ContextCtor();
      this.master = this.ctx.createGain();
      this.master.gain.value = this.muted ? 0 : permille(AUDIO_MASTER_GAIN_PERMILLE);
      this.master.connect(this.ctx.destination);
      this.buses.sfx = this._makeBus(AUDIO_SFX_GAIN_PERMILLE);
      this.buses.ui = this._makeBus(AUDIO_UI_GAIN_PERMILLE);
      this.buses.music = this._makeBus(AUDIO_MUSIC_GAIN_PERMILLE);
      this._noiseBuffer = this._makeNoiseBuffer();
      this.unlocked = true;
      if (this.ctx.state === 'suspended') this.ctx.resume?.();
    } catch {
      this.ctx = null;
      this.unlocked = false;
    }
    return this.active;
  }

  _makeBus(permilleValue) {
    const g = this.ctx.createGain();
    g.gain.value = permille(permilleValue);
    g.connect(this.master);
    return g;
  }

  _makeNoiseBuffer() {
    const len = Math.floor(this.ctx.sampleRate * 0.5);
    const buffer = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < len; i += 1) data[i] = Math.random() * 2 - 1;
    return buffer;
  }

  setMuted(muted) {
    this.muted = !!muted;
    if (this.master && this.ctx) {
      this.master.gain.setTargetAtTime(
        this.muted ? 0 : permille(AUDIO_MASTER_GAIN_PERMILLE),
        this.ctx.currentTime,
        0.01,
      );
    }
  }

  /**
   * Consume a decoded EventBatch's event array.  `camera` supplies the world
   * centre (px) for panning/attenuation; without it every sound plays centred.
   * No-op when the bus is inert.
   */
  consumeEvents(events, camera) {
    if (!this.active || !Array.isArray(events)) return;
    for (const ev of events) this._consumeEvent(ev, camera);
  }

  _consumeEvent(ev, camera) {
    const soundId = EVENT_SOUND[ev.kind];
    if (!soundId) return;
    const sound = SOUNDS[soundId];
    if (!sound) return;

    const tick = Number.isFinite(ev.tick) ? ev.tick : 0;
    const cooldown = SOUND_COOLDOWN_TICKS[soundId] || 0;
    if (cooldown > 0) {
      const last = this.lastPlayedTick[soundId];
      if (last != null && tick - last < cooldown) return;
    }

    let pan = 0;
    let gain = 1;
    if (POSITIONAL_KINDS.has(ev.kind) && camera) {
      const wx = ev.x / SUBPIXELS_PER_PIXEL;
      const wy = ev.y / SUBPIXELS_PER_PIXEL;
      const dx = wx - camera.cx;
      const dy = wy - camera.cy;
      const dist = Math.hypot(dx, dy);
      gain = attenuationGain(dist);
      pan = panValue(dx);
      if (gain <= 0) return;
    }

    const token = ++this._voiceToken;
    const { accepted, evicted } = this.allocator.acquire(sound.priority, token);
    if (!accepted) return;
    if (evicted != null) this._stopVoice(evicted);

    const ok = this._play(soundId, sound, { pan, gain, token });
    if (!ok) {
      this.allocator.release(token);
      return;
    }
    this.lastPlayedTick[soundId] = tick;
  }

  _stopVoice(token) {
    const src = this._activeSources?.get(token);
    if (src) {
      try { src.stop(); } catch { /* already stopped */ }
    }
  }

  _play(soundId, sound, { pan, gain, token }) {
    if (!this.ctx) return false;
    this._activeSources = this._activeSources || new Map();
    const ctx = this.ctx;
    const now = ctx.currentTime;
    const bus = this.buses[sound.bus] || this.master;

    // Spatial gain -> optional stereo panner -> category bus -> master.
    const dest = ctx.createGain();
    dest.gain.value = gain;
    if (typeof ctx.createStereoPanner === 'function') {
      const panner = ctx.createStereoPanner();
      panner.pan.value = pan;
      dest.connect(panner);
      panner.connect(bus);
    } else {
      dest.connect(bus);
    }

    // Amplitude envelope on a dedicated gain node.
    const env = ctx.createGain();
    env.gain.setValueAtTime(sound.recipe.gain, now);
    env.gain.exponentialRampToValueAtTime(0.0001, now + sound.recipe.dur);
    env.connect(dest);

    let source;
    const recipe = sound.recipe;
    if (recipe.type === 'noise') {
      source = ctx.createBufferSource();
      source.buffer = this._noiseBuffer;
      const filter = ctx.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.value = recipe.filter;
      source.connect(filter);
      filter.connect(env);
    } else {
      source = ctx.createOscillator();
      source.type = recipe.wave;
      source.frequency.setValueAtTime(recipe.freq, now);
      source.frequency.exponentialRampToValueAtTime(Math.max(1, recipe.freqEnd), now + recipe.dur);
      source.connect(env);
    }

    this._activeSources.set(token, source);
    source.onended = () => {
      this._activeSources.delete(token);
      this.allocator.release(token);
    };
    source.start(now);
    source.stop(now + recipe.dur + 0.02);
    return true;
  }

  destroy() {
    for (const src of this._activeSources?.values() || []) {
      try { src.stop(); } catch { /* ignore */ }
    }
    this._activeSources?.clear();
    this.allocator.voices.length = 0;
    try { this.ctx?.close?.(); } catch { /* ignore */ }
    this.ctx = null;
    this.unlocked = false;
  }
}

export default AudioBus;
