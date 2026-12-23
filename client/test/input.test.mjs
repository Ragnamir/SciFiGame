import { test } from 'node:test';
import assert from 'node:assert/strict';
import { InputSampler, KEYMAP } from '../src/input.js';
import { BUTTON_JUMP, BUTTON_FIRE, BUTTON_ALT_FIRE, BUTTON_CROUCH } from '../src/constants.js';

function down(sampler, code) {
  sampler.press({ code, preventDefault() {} });
}
function up(sampler, code) {
  sampler.release({ code });
}

test('no keys yields a zero sample with rising seq', () => {
  const s = new InputSampler();
  const a = s.sample(0, 0);
  const b = s.sample(0, 0);
  assert.equal(a.seq, 0);
  assert.equal(b.seq, 1);
  assert.equal(a.moveX, 0);
  assert.equal(a.buttons, 0);
});

test('movement keys combine and clamp to [-1,1]', () => {
  const s = new InputSampler();
  down(s, 'KeyA');
  assert.equal(s.sample(0, 0).moveX, -1);
  down(s, 'KeyD');
  assert.equal(s.sample(0, 0).moveX, 0); // both pressed cancel
  release_pair();
  function release_pair() { up(s, 'KeyA'); up(s, 'KeyD'); }
  down(s, 'ArrowRight');
  down(s, 'KeyD');
  assert.equal(s.sample(0, 0).moveX, 1); // clamped
});

test('action keys set the button bitmask', () => {
  const s = new InputSampler();
  down(s, 'Space');
  down(s, 'KeyK');
  down(s, 'KeyL');
  down(s, 'KeyC');
  const sample = s.sample(0, 0);
  assert.equal(sample.buttons, BUTTON_JUMP | BUTTON_FIRE | BUTTON_ALT_FIRE | BUTTON_CROUCH);
});

test('held keys stay applied across samples; release clears', () => {
  const s = new InputSampler();
  down(s, 'KeyD');
  assert.equal(s.sample(0, 0).moveX, 1);
  assert.equal(s.sample(0, 0).moveX, 1);
  up(s, 'KeyD');
  assert.equal(s.sample(0, 0).moveX, 0);
});

test('aim vector is sampled and retained when unspecified', () => {
  const s = new InputSampler();
  const a = s.sample(100, 200);
  assert.equal(a.aimX, 100);
  const b = s.sample(undefined, undefined);
  assert.equal(b.aimX, 100);
  const c = s.sample(50, 60);
  assert.equal(c.aimX, 50);
});

test('withDirection merges a catch-up assist without losing the base', () => {
  const s = new InputSampler();
  const base = { seq: 0, moveX: 0, moveY: 0, buttons: 0, aimX: 0, aimY: 0 };
  assert.equal(s.withDirection(base, 1).moveX, 1);   // assist foreward
  assert.equal(s.withDirection(base, -1).moveX, -1); // assist backward
  assert.equal(s.withDirection(base, 0).moveX, 0);
  const held = { ...base, moveX: -1 };
  assert.equal(s.withDirection(held, 1).moveX, 0);   // clamped sum
});

test('blur clears all held keys', () => {
  const s = new InputSampler();
  down(s, 'KeyD');
  down(s, 'Space');
  s._onBlur();
  const sample = s.sample(0, 0);
  assert.equal(sample.moveX, 0);
  assert.equal(sample.buttons, 0);
});

test('mouse buttons drive the fire channels', () => {
  const s = new InputSampler();
  s._pointerDown({ button: 0, preventDefault() {} });
  assert.equal(s.sample(0, 0).buttons, BUTTON_FIRE);
  s._pointerDown({ button: 2, preventDefault() {} });
  assert.equal(s.sample(0, 0).buttons, BUTTON_FIRE | BUTTON_ALT_FIRE);
  s._pointerUp({ button: 0 });
  assert.equal(s.sample(0, 0).buttons, BUTTON_ALT_FIRE);
  s._pointerUp({ button: 2 });
  assert.equal(s.sample(0, 0).buttons, 0);
});

test('blur clears held mouse buttons', () => {
  const s = new InputSampler();
  s._pointerDown({ button: 0, preventDefault() {} });
  s._onBlur();
  assert.equal(s.sample(0, 0).buttons, 0);
});

test('KEYMAP covers the documented buttons', () => {
  assert.equal(KEYMAP.Space.button, BUTTON_JUMP);
  assert.equal(KEYMAP.KeyK.button, BUTTON_FIRE);
  assert.equal(KEYMAP.KeyL.button, BUTTON_ALT_FIRE);
  assert.equal(KEYMAP.KeyC.button, BUTTON_CROUCH);
});