/**
 * Keyboard input sampler.  Produces a monotonic sequence of input samples
 * (one per 30 Hz tick) from the currently-pressed keys plus the mouse aim
 * vector.  The bootstrapper routes `sample(aimX, aimY)` calls from the game
 * loop into this module, and the network layer encodes each sample.
 *
 * Buttons mirror `Simulation.Buttons` (JUMP=1, FIRE=2, ALT_FIRE=4, CROUCH=8,
 * USE=16).  `moveX`/`moveY` are clamped to -1..1.
 */

import { BUTTON_JUMP, BUTTON_FIRE, BUTTON_ALT_FIRE, BUTTON_CROUCH } from './constants.js';

export const KEYMAP = {
  // movement
  KeyA: { moveX: -1 },
  KeyD: { moveX: 1 },
  ArrowLeft: { moveX: -1 },
  ArrowRight: { moveX: 1 },
  KeyW: { moveY: 1 },
  KeyS: { moveY: -1 },
  ArrowUp: { moveY: 1 },
  ArrowDown: { moveY: -1 },
  // actions
  Space: { button: BUTTON_JUMP },
  KeyJ: { button: BUTTON_JUMP },
  KeyK: { button: BUTTON_FIRE },
  KeyL: { button: BUTTON_ALT_FIRE },
  KeyC: { button: BUTTON_CROUCH },
  ShiftLeft: { button: BUTTON_CROUCH },
  ShiftRight: { button: BUTTON_CROUCH },
  KeyE: { button: 16 }, // USE
};

export class InputSampler {
  constructor() {
    this.seq = 0;
    this.keys = new Set();       // currently held keydown codes
    this.enabled = true;
    this.lastSample = { moveX: 0, moveY: 0, buttons: 0, aimX: 0, aimY: 0 };
    this._onDown = this._keyDown.bind(this);
    this._onUp = this._keyUp.bind(this);
    this._onBlur = () => this.keys.clear();
  }

  _keyDown(e) {
    if (this.keys.has(e.code)) return;
    this.keys.add(e.code);
    if (e.code.startsWith('Key') || e.code.startsWith('Arrow') ||
        e.code === 'Space' || e.code === 'ShiftLeft' || e.code === 'ShiftRight') {
      e.preventDefault?.();
    }
  }

  _keyUp(e) {
    this.keys.delete(e.code);
  }

  /** Attach to a DOM element (window/document). No-op in Node. */
  attach(win = globalThis.window) {
    if (!win) return;
    win.addEventListener('keydown', this._onDown);
    win.addEventListener('keyup', this._onUp);
    win.addEventListener('blur', this._onBlur);
  }

  detach(win = globalThis.window) {
    if (!win) return;
    win.removeEventListener('keydown', this._onDown);
    win.removeEventListener('keyup', this._onUp);
    win.removeEventListener('blur', this._onBlur);
  }

  press(e) { this._keyDown(e); }
  release(e) { this._keyUp(e); }

  /**
   * Compute the next tick's sample.  `aimX/aimY` are world-space aim from the
   * mouse; pass `undefined` to keep the previous aim (e.g. when a gamepad is
   * doing the aiming).
   */
  sample(aimX, aimY) {
    let moveX = 0;
    let moveY = 0;
    let buttons = 0;
    for (const c of this.keys) {
      const k = KEYMAP[c];
      if (!k) continue;
      if (k.moveX) moveX += k.moveX;
      if (k.moveY) moveY += k.moveY;
      if (k.button) buttons |= k.button;
    }
    moveX = Math.max(-1, Math.min(1, moveX));
    moveY = Math.max(-1, Math.min(1, moveY));
    if (aimX !== undefined) this.lastSample.aimX = aimX;
    if (aimY !== undefined) this.lastSample.aimY = aimY;
    const s = {
      seq: this.seq++,
      moveX,
      moveY,
      buttons,
      aimX: this.lastSample.aimX,
      aimY: this.lastSample.aimY,
    };
    this.lastSample = s;
    return s;
  }

  /** Merge a temporary directional override (catch-up assist, TBD-1). */
  withDirection(base, addX) {
    if (!addX) return base;
    const moveX = Math.max(-1, Math.min(1, base.moveX + addX));
    return { ...base, moveX };
  }
}

export default { InputSampler, KEYMAP };