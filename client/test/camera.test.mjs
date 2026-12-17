import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  Camera, planCameraTarget, catchUpDirection,
  CAMERA_ZOOM_BASE, CAMERA_ZOOM_MIN, CATCHUP_MARGIN_PX,
  subToPx, sectionIndexForWorldX,
} from '../src/camera.js';

const feets = (...pts) => pts.map(([x, y]) => ({ x, y }));

test('planCameraTarget holds a single player at base zoom with ground framing', () => {
  const t = planCameraTarget(feets([120, 0]), 1280, 720);
  assert.equal(t.zoom, CAMERA_ZOOM_BASE);
  assert.equal(t.cx, 120);
  // Ground parks at GROUND_SCREEN_FRACTION of the viewport height:
  // cy = vh * (0.9 - 0.5) / zoom = 720 * 0.4 / 1.5 = 192.
  assert.equal(t.cy, 192);
});

test('planCameraTarget zooms out to fit a wide team but never below the floor', () => {
  const wide = feets([-2000, 0], [2000, 0], [2100, 0]);
  const t = planCameraTarget(wide, 1280, 720);
  // 4200px spread at full zoom = 853px visible; we MUST zoom out.
  assert.ok(t.zoom < CAMERA_ZOOM_BASE, `zoom=${t.zoom} should shrink`);
  assert.ok(t.zoom >= CAMERA_ZOOM_MIN, `zoom=${t.zoom} should respect floor`);
  // The floor of 1.0 shows 1280px; the 4200px team cannot fit, so the camera
  // must sit at the centroid (accepted "some leave the view").
  assert.equal(t.cx, 50);
});

test('planCameraTarget clamps to the loaded world horizontally', () => {
  const nearLeft = feets([-4000, 0]);
  const t = planCameraTarget(nearLeft, 1280, 720, {
    worldMinX: -4096, worldMaxX: 4096,
  });
  const fw = 1280 / t.zoom;
  assert.ok(t.cx >= -4096 + fw / 2 - 1, `cx=${t.cx} must not show void left`);
  assert.ok(t.cx <= 4096 - fw / 2 + 1, `cx=${t.cx} must not show void right`);
});

test('catchUpDirection nudges an off-screen player back in (TBD-1)', () => {
  // Player behind the left edge.
  assert.equal(catchUpDirection(-5000, -853, 853), 1);
  // Player ahead of the right edge.
  assert.equal(catchUpDirection(9000, -853, 853), -1);
  // Inside the view, nothing.
  assert.equal(catchUpDirection(0, -853, 853), 0);
  // Just outside the margin still nudges.
  assert.equal(catchUpDirection(-856, -853, 853), 1);
  assert.equal(catchUpDirection(857, -853, 853), -1);
});

test('planCameraTarget shifts toward the average aim, capped to fractions of the half-viewport', () => {
  const t = planCameraTarget(feets([120, 0]), 1280, 720, { aimX: 1000, aimY: 0 });
  const fw = 1280 / t.zoom;
  const cap = fw / 2 * 0.18; // AIM_OFFSET_MAX_FRACTION_X
  assert.ok(t.cx > 120 && t.cx <= 120 + cap, `cx=${t.cx} should pull forward but stay capped (cap=${cap})`);
  // Pure-vertical aim still pulls sideways less than the horizontal cap.
  const tu = planCameraTarget(feets([120, 0]), 1280, 720, { aimX: 0, aimY: 1000 });
  assert.ok(tu.cy !== 192, 'vertical aim pulls cy downward (screen) from the ground framing');
});

test('aim offset must not grow the view — the zoom is unchanged by aim', () => {
  const base = planCameraTarget(feets([120, 0]), 1280, 720);
  const aimed = planCameraTarget(feets([120, 0]), 1280, 720, { aimX: 5000, aimY: 0 });
  assert.equal(aimed.zoom, base.zoom, 'aim only shifts centre, never zoom');
});

test('CATCHUP_MARGIN_PX threshold is respected', () => {
  // A player exactly at the margin boundary nudges in.
  assert.equal(catchUpDirection(-853 - CATCHUP_MARGIN_PX, -853, 853), 1);
  // Inside the margin but outside the frame, nudge.
  assert.equal(catchUpDirection(-860, -853, 853), 1);
});

test('Camera.worldToScreen maps world y-up to screen y-down at base zoom', () => {
  const c = new Camera(1280, 720);
  const ground = c.worldToScreen(0, 0);
  assert.equal(ground.y, 360); // vh/2 when centered on ground
  const up = c.worldToScreen(0, 88);
  assert.equal(up.y, 360 - 88 * 1.5);
});

test('Camera.lerp moves toward targets', () => {
  const c = new Camera(1280, 720);
  c.targetCx = 100;
  c.targetCy = 0;
  c.targetZoom = 1.0;
  c.lerp(1 / 30);
  assert.ok(c.cx > 0 && c.cx < 100, `cx=${c.cx} eased toward 100`);
  assert.ok(c.zoom < CAMERA_ZOOM_BASE && c.zoom > CAMERA_ZOOM_MIN,
    `zoom=${c.zoom} eased toward 1.0`);
});

test('subToPx converts fixed point', () => {
  assert.equal(subToPx(1600), 100);
});

test('sectionIndexForWorldX uses floor division for negative x', () => {
  assert.equal(sectionIndexForWorldX(-1), -1);
  assert.equal(sectionIndexForWorldX(0), 0);
  assert.equal(sectionIndexForWorldX(1024), 1);
});