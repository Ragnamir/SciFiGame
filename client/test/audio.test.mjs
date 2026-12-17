import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  AudioBus,
  VoiceAllocator,
  EVENT_SOUND,
  SOUNDS,
  SOUND_COOLDOWN_TICKS,
  POSITIONAL_KINDS,
  attenuationGain,
  panValue,
} from '../src/audio.js';
import {
  AUDIO_VOICE_CAP,
  AUDIO_FULL_DIST_PX,
  AUDIO_MAX_DIST_PX,
  AUDIO_PAN_MAX_PX,
  AUDIO_SHOT_FIRED_COOLDOWN_TICKS,
  AUDIO_MELEE_HIT_COOLDOWN_TICKS,
} from '../src/constants.js';

test('every server event kind 1..11 maps to a declared sound', () => {
  for (let kind = 1; kind <= 11; kind += 1) {
    const id = EVENT_SOUND[kind];
    assert.ok(id, `kind ${kind} has no sound id`);
    assert.ok(SOUNDS[id], `sound ${id} for kind ${kind} is not declared`);
  }
});

test('declared sounds all use a known category bus', () => {
  for (const [id, s] of Object.entries(SOUNDS)) {
    assert.ok(['sfx', 'ui', 'music'].includes(s.bus), `${id} has bad bus ${s.bus}`);
    assert.ok(s.recipe && (s.recipe.type === 'tone' || s.recipe.type === 'noise'));
  }
});

test('positional kinds are exactly the positioned events', () => {
  // 1..4 (join/leave/world start/stop) are centred; 5..11 carry a position.
  assert.deepEqual([...POSITIONAL_KINDS].sort((a, b) => a - b), [5, 6, 7, 8, 9, 10, 11]);
});

test('cooldowns mirror the protocol constants for noisy events', () => {
  assert.equal(SOUND_COOLDOWN_TICKS.shot_fired, AUDIO_SHOT_FIRED_COOLDOWN_TICKS);
  assert.equal(SOUND_COOLDOWN_TICKS.melee_hit, AUDIO_MELEE_HIT_COOLDOWN_TICKS);
});

test('attenuation is full within range, linear in between, silent past max', () => {
  assert.equal(attenuationGain(AUDIO_FULL_DIST_PX - 1), 1);
  assert.equal(attenuationGain(AUDIO_MAX_DIST_PX), 0);
  assert.equal(attenuationGain(AUDIO_MAX_DIST_PX + 500), 0);
  const mid = (AUDIO_FULL_DIST_PX + AUDIO_MAX_DIST_PX) / 2;
  assert.ok(Math.abs(attenuationGain(mid) - 0.5) < 1e-9);
  // Monotonic non-increasing with distance.
  assert.ok(attenuationGain(200) >= attenuationGain(600));
});

test('pan saturates at the configured max offset and centres at zero', () => {
  assert.equal(panValue(0), 0);
  assert.equal(panValue(AUDIO_PAN_MAX_PX), 1);
  assert.equal(panValue(-AUDIO_PAN_MAX_PX), -1);
  assert.equal(panValue(AUDIO_PAN_MAX_PX * 5), 1);
  assert.equal(panValue(-AUDIO_PAN_MAX_PX * 5), -1);
  assert.ok(Math.abs(panValue(AUDIO_PAN_MAX_PX / 2) - 0.5) < 1e-9);
});

test('VoiceAllocator admits up to the cap then steals the lowest priority', () => {
  const a = new VoiceAllocator(3);
  assert.equal(a.acquire(1, 'a').accepted, true);
  assert.equal(a.acquire(2, 'b').accepted, true);
  assert.equal(a.acquire(3, 'c').accepted, true);
  assert.equal(a.size, 3);

  // Full: a low-priority request is rejected.
  assert.equal(a.acquire(1, 'd').accepted, false);
  assert.equal(a.size, 3);

  // A higher-priority request evicts the current lowest (priority 1, 'a').
  const r = a.acquire(4, 'e');
  assert.equal(r.accepted, true);
  assert.equal(r.evicted, 'a');
  assert.equal(a.size, 3);
});

test('VoiceAllocator release frees a slot', () => {
  const a = new VoiceAllocator(2);
  a.acquire(1, 'x');
  a.acquire(1, 'y');
  assert.equal(a.acquire(1, 'z').accepted, false);
  a.release('x');
  assert.equal(a.acquire(1, 'z').accepted, true);
});

test('AudioBus is inert without an AudioContext (headless / tests)', () => {
  const bus = new AudioBus({ AudioContext: undefined });
  // Force-disable any accidental global by passing undefined; unlock must not throw.
  assert.equal(bus.unlock(), false);
  assert.equal(bus.active, false);
  // consumeEvents on an inert bus is a no-op and must not throw.
  assert.doesNotThrow(() => bus.consumeEvents([{ kind: 7, tick: 1, x: 0, y: 0 }], null));
});

test('default voice cap is the protocol value', () => {
  assert.equal(new VoiceAllocator().cap, AUDIO_VOICE_CAP);
  assert.equal(new AudioBus({ AudioContext: undefined }).allocator.cap, AUDIO_VOICE_CAP);
});
