/**
 * Stage 9 browser bootstrap.  Wires the framework-free modules (network, input,
 * state, camera, hud) into a PixiJS render loop:
 *
 * - POST /api/sessions to create (or reuse) a session, then POST .../join.
 * - Open the WebSocket transport from the join response.
 * - Every 30 Hz tick: sample keyboard input (plus the TBD-1 catch-up assist),
 *   send an InputBatch, then render the world + HUD through the camera.
 *
 * The Pixi `Application` is created lazily in the browser (this module is not
 * imported by Node tests).
 */

import { Application, Text, TextureSource } from 'pixi.js';
import { NetClient } from './network.js';
import { InputSampler } from './input.js';
import { GameState } from './state.js';
import { Camera, planCameraTarget, CatchUpAssist, subToPx } from './camera.js';
import { SceneRenderer } from './renderer.js';
import { Hud } from './hud.js';
import { HudView } from './hudview.js';
import { AudioBus } from './audio.js';
import { WorldWindow } from './world.js';
import { encodeTimeSync, encodeInputBatch } from './protocol.js';
import { TICK_HZ, ZOOM_BASE } from './constants.js';

// Stage 9 zoom: 1.5 base and 1.0 floor, always with integer nearest-neighbor
// sprite scaling.  Making it a TextureSource *default* (not per-texture) keeps
// pixel sprites crisp even when a zoom-out fits a wider team in frame.
TextureSource.defaultOptions.scaleMode = 'nearest';

const SESSION_ID = 'stage9-client';

function el(id) {
  return document.getElementById(id);
}

export class Stage9Boot {
  /**
   * @param opts.httpBase POST /api base (defaults to same-origin)
   */
  constructor(opts = {}) {
    this.httpBase = opts.httpBase || '/';
    this.net = new NetClient({ httpBase: this.httpBase });
    this.input = new InputSampler();
    this.catchUp = new CatchUpAssist();
    this.state = new GameState();
    this.hud = new Hud({});
    this.audio = new AudioBus();
    // `audio:false` fully disables sound (headless runs, QA silent scenarios).
    this.audioEnabled = opts.audio !== false;
    if (this.audioEnabled) this.audio.setMuted(this._readAudioMuted());
    this.timeSync = { last: null, rtt: 0, offsetMs: 0 };
    this.name = opts.name || 'pilot';
    this.vw = opts.width ?? 1280;
    this.vh = opts.height ?? 720;
    this.elapsed = 0;
  }

  /** Build the Pixi app, camera, renderer and HUD view (browser only). */
  async initApp() {
    this.app = new Application();
    await this.app.init({
      width: this.vw,
      height: this.vh,
      backgroundColor: 0x0d1117,
      resolution: Math.min(2, window.devicePixelRatio || 1),
      autoDensity: true,
      antialias: false,
    });
    this.canvas = this.app.canvas;
    this.canvas.id = 'game-canvas';
    this.canvas.style.position = 'fixed';
    this.canvas.style.inset = '0';
    this.canvas.style.width = '100vw';
    this.canvas.style.height = '100vh';
    this.canvas.style.zIndex = '0';
    document.body.appendChild(this.canvas);
    // Stage 9: disable the right-click context menu over the game so a
    // misclick never pops the browser menu out of the play area.
    this._onContextMenu = (e) => e.preventDefault();
    window.addEventListener('contextmenu', this._onContextMenu);
    this.input.attach(window);
    // `M` toggles mute (persisted) so QA can run silent scenarios on demand.
    this._onKeyDown = (e) => {
      if (e.key === 'm' || e.key === 'M') this.toggleAudioMute();
    };
    window.addEventListener('keydown', this._onKeyDown);

    this.camera = new Camera(this.vw, this.vh);

    this.renderer = new SceneRenderer({
      stage: this.app.stage,
      width: this.vw,
      height: this.vh,
    });
    this.hudView = new HudView({
      stage: this.app.stage,
      hud: this.hud,
      width: this.vw,
      height: this.vh,
      textFactory: (text, style) => new Text({
        text,
        style: { fontFamily: 'monospace', fontSize: 12, fill: 0xe8eef8, ...style },
      }),
    });
    window.addEventListener('resize', () => this._onResize());

    // Aim: track the pointer in screen px; the sampler keeps its own aim.
    // A window-level listener is used instead of Pixi stage events because
    // the stage has no hit area, so `pointermove` on it never fires.
    this._onPointerMove = (e) => {
      this.pointerScreen = { x: e.clientX, y: e.clientY };
    };
    window.addEventListener('pointermove', this._onPointerMove);
    this.pointerScreen = { x: this.vw / 2, y: this.vh / 2 };

    if (this.wsUrl) {
      await this.net.connect(this.wsUrl, (m) => this._handleMessage(m));
    }
  }

  _onResize() {
    this.vw = window.innerWidth;
    this.vh = window.innerHeight;
    this.app.renderer.resize(this.vw, this.vh);
    this.camera.resize(this.vw, this.vh);
    this.renderer.resize(this.vw, this.vh);
    this.hudView.resize(this.vw, this.vh);
  }

  /** Browser entry: wire the join screen and wait for user interaction. */
  async run() {
    this.screenEl = el('boot-screen');
    this.statusEl = el('status-line');
    this.joinBtn = el('join-button');
    this.nameInput = el('name-input');
    this.nameInput.value = this.name;
    this.log('Enter a name and press Join.');

    this.joinBtn.addEventListener('click', () => this._onJoin());
    this.nameInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') this._onJoin();
    });
  }

  log(msg, isError = false) {
    if (this.statusEl) {
      this.statusEl.textContent = msg;
      this.statusEl.classList.toggle('error', isError);
    }
  }

  /** Persisted mute flag (localStorage); defaults to unmuted when absent. */
  _readAudioMuted() {
    try {
      return globalThis.localStorage?.getItem('audioMuted') === '1';
    } catch {
      return false;
    }
  }

  /** Toggle mute and persist the choice so QA can run silent scenarios. */
  toggleAudioMute() {
    if (!this.audioEnabled) return true;
    const next = !this.audio.muted;
    this.audio.setMuted(next);
    try {
      globalThis.localStorage?.setItem('audioMuted', next ? '1' : '0');
    } catch { /* storage unavailable */ }
    return next;
  }

  async _onJoin() {
    this.name = (this.nameInput.value || '').trim() || 'pilot';
    this.joinBtn.disabled = true;
    // The join click is the user gesture that unlocks the audio bus; it stays
    // suspended until this runs (browser autoplay policy).
    if (this.audioEnabled) this.audio.unlock();
    try {
      this.log('creating session…');
      let res;
      try {
        res = await this.net.createSession(SESSION_ID, 1);
      } catch {
        // Session id already in use → pick a unique one rather than retrying.
        res = await this.net.createSession(`${SESSION_ID}-${Date.now()}`, 1);
      }
      this.log(`joining as ${this.name}…`);
      const join = await this.net.joinSession(res.sessionId, this.name);
      this.wsUrl = join.wsUrl;
      this.state.self = { playerId: join.playerId, config: join.config, wsUrl: join.wsUrl };
      this.hud.setSelf(join.playerId);
      this.worldWindow = new WorldWindow(join.seed ?? 0, 0);
      await this.initApp();
      this._startLoop();
    } catch (err) {
      this.log(`join failed: ${err.message}`, true);
      this.joinBtn.disabled = false;
    }
  }

  _startLoop() {
    if (this.screenEl) this.screenEl.style.display = 'none';
    this.lastFrame = performance.now();
    let acc = 0;
    const self = this;
    const frame = (now) => {
      const dt = Math.min(0.1, (now - self.lastFrame) / 1000);
      self.lastFrame = now;
      acc += dt;
      while (acc >= 1 / TICK_HZ) {
        acc -= 1 / TICK_HZ;
        self._tick(self.elapsed++);
      }
      self._render(dt);
      requestAnimationFrame(frame);
    };
    this._sendTimeSync();
    this._timeSyncTimer = setInterval(() => this._sendTimeSync(), 5000);
    requestAnimationFrame(frame);
  }

  _sendTimeSync() {
    if (this.net.isOpen()) {
      this.net.send(encodeTimeSync(Date.now(), 0, this.state.tick ?? 0));
    }
  }

  /** One 30 Hz tick of the client: sample input, apply TBD-1 assist, send. */
  _tick() {
    const me = this.state.selfEntity();
    let aim;
    if (me && this.camera && this.pointerScreen) {
      const z = this.camera.zoom;
      const wx = (this.pointerScreen.x - this.vw / 2) / z + this.camera.cx;
      const wy = this.camera.cy - (this.pointerScreen.y - this.vh / 2) / z;
      aim = {
        x: Math.round(wx - subToPx(me.pos.x)),
        y: Math.round(wy - subToPx(me.pos.y)),
      };
    }
    let sample = this.input.sample(aim?.x, aim?.y);
    this.lastAim = aim ?? null;
    // TBD-1: if the local player fell behind the team camera, nudge them back
    // into frame via a legal client input (never a teleport).
    if (me && this.camera) {
      const view = this.camera.viewWorld();
      const px = subToPx(me.pos.x);
      const dir = this.catchUp.update(px,
        this.camera.cx - view.w / 2, this.camera.cx + view.w / 2,
        { state: me.state });
      sample = this.input.withDirection(sample, dir);
    }
    if (this.net.isOpen() && this.state.self) {
      this.net.send(encodeInputBatch({
        playerId: this.state.self.playerId,
        inputs: [sample],
      }));
    }
  }

  /** Interpolate and draw one frame. */
  _render(dt) {
    if (!this.camera) return;
    const living = this.state.livingPlayers().map((e) => ({
      x: subToPx(e.pos.x),
      y: subToPx(e.pos.y),
    }));
    const world = this.state.world ?? {};
    const plan = planCameraTarget(living, this.vw, this.vh, {
      groundY: world.groundY ?? 0,
      worldMinX: world.minX,
      worldMaxX: world.maxX,
      aimX: this.lastAim?.x ?? 0,
      aimY: this.lastAim?.y ?? 0,
    });
    this.camera.targetCx = plan.cx;
    this.camera.targetCy = plan.cy;
    this.camera.targetZoom = plan.zoom;
    this.camera.lerp(dt);

    this.renderer.sync(this.state, this.camera, this.worldWindow);
    this.hudView.drawStatic(this.state, this.camera);
    this.hudView.syncMarkers(this.state, this.camera);
    this.hudView.drawToasts(this.state, Date.now());
  }

  _handleMessage(m) {
    const { body, payload } = m;
    switch (body) {
      case 'welcome':
        this.state.applyWorldInfo(payload.world ?? null, payload.world?.layoutHash);
        this.state.self = this.state.self ?? {};
        this.state.self.playerId = payload.playerId;
        this.state.self.config = payload.config;
        if (payload.timeSync) this._absorbTimeSync(payload.timeSync);
        this.log(`welcome — you are player ${payload.playerId}`);
        break;
      case 'snapshot':
        this.state.applySnapshot(payload);
        break;
      case 'update':
        this.state.applyUpdate(payload);
        break;
      case 'events':
        this.state.accumulateEvents(payload);
        for (const ev of payload.events || []) this.hud.consumeEvent(ev, this.state);
        // Second consumer of the same decoded batch: audio.  Presentation
        // only — it never touches state, input or the wire protocol.
        if (this.audioEnabled) this.audio.consumeEvents(payload.events, this.camera);
        break;
      case 'timeSync':
        this._absorbTimeSync(payload);
        break;
      case 'error':
        this.log(`server error: ${payload.message}`, true);
        break;
      case 'closed':
        this.log(`session closed: ${payload.reason}`, true);
        break;
      default:
        break;
    }
  }

  _absorbTimeSync(ts) {
    const now = Date.now();
    if (!this.timeSync.last) {
      this.timeSync.last = now;
      return;
    }
    const rtt = now - this.timeSync.last;
    const latency = rtt / 2;
    const skew = ts.serverTimeMs - (ts.clientTimeMs + latency);
    this.timeSync.rtt = this.timeSync.rtt * 0.7 + rtt * 0.3;
    this.timeSync.offsetMs = this.timeSync.offsetMs * 0.7 + skew * 0.3;
    this.timeSync.last = now;
  }

  destroy() {
    if (this._timeSyncTimer) clearInterval(this._timeSyncTimer);
    if (this._onContextMenu) window.removeEventListener('contextmenu', this._onContextMenu);
    if (this._onKeyDown) window.removeEventListener('keydown', this._onKeyDown);
    if (this._onPointerMove) window.removeEventListener('pointermove', this._onPointerMove);
    this.input.detach(window);
    this.net.close();
    this.audio.destroy();
    this.app?.destroy(true);
  }
}

/**
 * Entry point used by index.html.
 */
export async function bootInto(opts = {}) {
  const boot = new Stage9Boot(opts);
  window.__stage9 = boot;
  await boot.run();
  return boot;
}

if (typeof document !== 'undefined') {
  bootInto({}).catch((err) => console.error('stage9 boot failed:', err));
}