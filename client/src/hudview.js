/**
 * Stage 9 HUD rendering — the Pixi half of the HUD.  The pure data assembly
 * lives in `Hud` (src/hud.js); this class turns that data into screen-space
 * Graphics/Text on a container the camera never touches.
 *
 * Text is created through an injectable factory so Node tests can run without
 * a DOM (`@pixi/text-html` needs a canvas; the default factory used in the
 * browser is set by main.js).
 */

import { Container, Graphics } from 'pixi.js';
import { subToPx } from './camera.js';

const BG_ALPHA = 0.55;
const PANEL = 0x0a0f16;
const BAR_BG = 0x1a2230;
const BAR_FG = 0x4ade80;
const BAR_WIDTH = 220;
const BAR_HEIGHT = 14;
const FONT = '10px monospace';
const TEXT_COLOR = 0xe8eef8;

/** Round a rect so tests can assert exact-ish geometry without float drift. */
const r2 = (v) => Math.round(v * 8) / 8;

export class HudView {
  /**
   * @param opts.hud Hud instance with the pure data logic
   * @param opts.stage Pixi Container to attach to (or a stub)
   * @param opts.width/opts.height viewport in CSS px
   * @param opts.textFactory (text, style?) -> { set text (), set style (), set position () } 
   */
  constructor(opts = {}) {
    this.hud = opts.hud;
    this.root = new Container();
    this.width = opts.width ?? 1280;
    this.height = opts.height ?? 720;
    this.textFactory = opts.textFactory ?? defaultTextBlock;
    this.container = opts.stage || this.root;
    this.container.addChild(this.root);

    this.rosterRows = [];
    this.staticChildren = new Set();
    this.markerLayer = new Container();
    this.toastLayer = new Container();
    this.minimapLayer = new Container();
    this.downedLayer = new Container();
    this.root.addChild(this.markerLayer);
    this.root.addChild(this.toastLayer);
    this.root.addChild(this.minimapLayer);
    this.root.addChild(this.downedLayer);

    this._markerSprites = new Map(); // playerId -> { g, label }
  }

  /** Remove and destroy every child of a layer (used for per-frame layers). */
  clearLayer(layer) {
    for (const ch of [...layer.children]) ch.destroy?.();
    layer.removeChildren();
  }

  resize(width, height) {
    this.width = width;
    this.height = height;
  }

  /** Drop the drawables `drawStatic` builds each frame (roster, self pill, magazine). */
  clearAll() {
    for (const drawable of this.staticChildren) {
      if (drawable?.parent) drawable.parent.removeChild(drawable);
      drawable?.destroy?.();
    }
    this.staticChildren.clear();
    this.rosterRows = [];
  }

  /** Track a per-frame drawable on the root so the next frame can replace it. */
  _addStatic(drawable) {
    this.root.addChild(drawable);
    this.staticChildren.add(drawable);
    return drawable;
  }

  /** Draw the roster bars, health bar, and minimap background once per resize/frames. */
  drawStatic(state, camera) {
    this.clearAll();
    const hud = this.hud;
    const rows = hud.roster(state);
    let y = 12;
    for (const row of rows) {
      const drawables = [];
      // panel
      const panel = new Graphics();
      panel.roundRect(10, y, 232, 26, 5).fill({ color: PANEL, alpha: BG_ALPHA });
      this._addStatic(panel);
      drawables.push(panel);
      // health bar backing + fill
      const bg = new Graphics();
      bg.rect(20, y + 9, 112, 8).fill({ color: BAR_BG, alpha: 0.9 });
      const frac = Math.max(0, Math.min(1, row.health / Math.max(1, row.maxHealth)));
      const fg = new Graphics();
      if (frac > 0) fg.rect(20, y + 9, 112 * frac, 8).fill({ color: BAR_FG });
      this._addStatic(bg);
      this._addStatic(fg);
      drawables.push(bg, fg);
      // label
      const label = this.textFactory(`${row.isMe ? '▸' : ' '}${row.name}`, {});
      label.setPosition(140, y + 5);
      this._addStatic(label);
      drawables.push(label);
      this.rosterRows.push({ ...row, drawables });
      y += 30;
    }

    // Self health pill at the bottom-left.
    const sf = hud.selfHealth(state);
    const bgSelf = new Graphics();
    bgSelf.roundRect(10, this.height - 40, BAR_WIDTH, 24, 6).fill({ color: PANEL, alpha: BG_ALPHA });
    const fgSelf = new Graphics();
    fgSelf.roundRect(14, this.height - 36, Math.max(2, (BAR_WIDTH - 8) * sf), 16, 4)
      .fill({ color: BAR_FG });
    const hpText = this.textFactory(`${Math.round(sf * 100)}%`, {});
    hpText.setPosition(18, this.height - 31);
    this._addStatic(bgSelf);
    this._addStatic(fgSelf);
    this._addStatic(hpText);

    // Stage 9 "own magazine": the live rounds/reload of the equipped channels
    // below the health pill, straight from the server entity.  A channel with
    // no magazine keeps the plain weapon label.
    const mag = hud.magazine(state.self?.config, state.selfEntity?.() ?? null);
    let magY = this.height - 14;
    for (const w of mag) {
      const color = w.reloading ? 0xffc540 : (w.mag === 0 ? 0xff6b6b : 0x8aafc8);
      const lab = this.textFactory(w.text, { fill: color, fontSize: 10 });
      lab.setPosition(14, magY);
      this._addStatic(lab);
      magY -= 14;
    }

    // Stage 9 "positions of allies": a compact minimap at the top-right.
    // Every player (self + allies) becomes a dot; the rectangle is the world
    // slice the camera currently shows, so the dots are always in camera space.
    this.clearLayer(this.minimapLayer);
    const mm = hud.minimap;
    const viewW = this.width / (camera?.zoom ?? 1);
    const left = (camera?.cx ?? 0) - viewW / 2;
    const right = left + viewW;
    const view = { left, right, top: mm.worldTopY, bottom: mm.worldBotY };
    const mmBg = new Graphics();
    mmBg.roundRect(this.width - mm.w - 10, 10, mm.w, mm.h, 4)
      .fill({ color: PANEL, alpha: BG_ALPHA });
    this.minimapLayer.addChild(mmBg);
    for (const [playerId, entityId] of state.players) {
      const e = state.entities.get(entityId);
      if (!e?.pos) continue;
      const p = hud.minimapProject(subToPx(e.pos.x), subToPx(e.pos.y), view);
      const dot = new Graphics();
      const colr = playerId === this.hud.selfPlayerId ? 0x4ade80 : (e.state === 2 ? 0xffc540 : 0x60e0ff);
      dot.circle(p.x, p.y, playerId === this.hud.selfPlayerId ? 3 : 2.5).fill({ color: colr });
      dot.position.set(this.width - mm.w - 10, 10);
      this.minimapLayer.addChild(dot);
    }

    // Stage 9 "timers for the fallen" (medic-timer prep): a per-row countdown
    // on downed players, so the future medic action has a visible value to
    // drive.  Drawn on the roster label line.
    this.clearLayer(this.downedLayer);
    for (const row of rows) {
      if (row.downed && row.playerId !== this.hud.selfPlayerId) {
        const secs = Math.floor(row.downedMs / 1000);
        const tm = this.textFactory(`⏱ ${secs}s`, { fill: 0xffc540, fontSize: 10 });
        tm.setPosition(240, 12 + (row.index - 1) * 30 + 8);
        this.downedLayer.addChild(tm);
      }
    }
  }

  /** Place (or clear) off-screen markers for players outside the frame (TBD-2). */
  syncMarkers(state, camera) {
    const vw = this.width, vh = this.height;
    const wanted = new Set();
    for (const [playerId, entityId] of state.players) {
      const e = state.entities.get(entityId);
      if (!e) continue;
      if (e.playerId === this.hud.selfPlayerId) continue;
      // Off-screen marker math uses world pixels; entity.pos is subpixels.
      const px = e.pos
        ? { pos: { x: subToPx(e.pos.x), y: subToPx(e.pos.y) } }
        : e;
      const pos = this.hud.offscreenPosition(px, camera, vw, vh);
      if (!pos) continue;
      wanted.add(playerId);
      let mk = this._markerSprites.get(playerId);
      if (!mk) {
        mk = { g: new Graphics(), label: this.textFactory('', {}) };
        mk.g.roundRect(-14, -14, 28, 28, 4).fill({ color: 0xffc540 });
        this.markerLayer.addChild(mk.g);
        this.markerLayer.addChild(mk.label);
        this._markerSprites.set(playerId, mk);
      }
      mk.label.text = e?.name || `P${playerId}`;
      mk.label.visible = true;
      mk.label.setPosition(pos.x * vw, pos.y * vh);
      mk.g.rotation = pos.angle + Math.PI / 4;
      mk.g.position.set(pos.x * vw, pos.y * vh);
      mk.g.visible = true;
    }
    for (const [id, mk] of this._markerSprites) {
      if (!wanted.has(id)) {
        mk.g.visible = false;
        mk.label.visible = false;
      }
    }
  }

  /** Draw a toast stack in the top-right corner (newest at the top). */
  drawToasts(state, nowMs) {
    const toasts = this.hud.tickToasts(nowMs);
    // clear previous toast drawables from the toast layer
    for (const ch of [...this.toastLayer.children]) ch.destroy?.();
    this.toastLayer.removeChildren();
    let y = 14;
    for (const t of toasts) {
      const g = new Graphics();
      g.roundRect(0, 0, 240, 26, 6).fill({ color: 0x123, alpha: 0.7 });
      const label = this.textFactory(t.text, {});
      label.setPosition(12, 5);
      const row = new Container();
      row.addChild(g);
      row.addChild(label);
      row.position.set(this.width - 250, y);
      this.toastLayer.addChild(row);
      y += 32;
    }
  }

  /** Metrics for tests: how many markers/rows/toasts/minimap dots are on screen. */
  metrics() {
    return {
      rosterRows: this.rosterRows.length,
      markerSprites: [...this._markerSprites.values()].filter((m) => m.g.visible).length,
      toasts: this.toastLayer.children.length,
      minimapDots: Math.max(0, this.minimapLayer.children.length - 1), // minus background
      minimapDrawn: this.minimapLayer.children.length > 0,
      downedTimers: this.downedLayer.children.length,
    };
  }
}

class TextBlock extends Container {
  constructor(text) {
    super();
    this._text = text ?? '';
    this.visible = true;
    this._style = {};
  }
  set text(v) {
    this._text = v;
    this.didChange = true;
  }
  get text() { return this._text; }
  set style(v) { this._style = v; }
  get style() { return this._style; }
  setPosition(x, y) { this.position.set(x, y); }
}

// Default headless text block: no canvas needed, satisfies the factory shape.
function defaultTextBlock(text, style) {
  const t = new TextBlock(text);
  t.style = style ?? {};
  return t;
}

export default { HudView, TextBlock };