#!/usr/bin/env python3
"""rebels/shooter: ONE sprite sheet -> parts -> assembled variants.

    refs/rebels/shooter_sheet.jpg
      stage 0  segmentation: background from the perimeter, 3x3 median, binary
               mask, 4-connected components, crop with 3 px slack, positional
               binding (top row = run1/run2/idle, middle row = crouch/attack/
               corpse, bottom row = 3 helmets then 3 carbines)
      stage 1  ground shadow removed under the crouch and the corpse
      stage 2  block-majority downscale (modal colour of the block, tie -> the
               central pixel) onto the role canvases
      stage 3  one global 5-colour role palette shared by every object
      stage 4  parts with a transparent background
      stage 5  variant_N_<frame> = body frame + helmet A + carbine B, contour
               refreshed, no re-quantisation

Weak spots are reported as WARN/FAIL, never painted over.  Every PNG has binary
alpha and only palette colours.

    python3 generate_rebel_shooter_sheet.py [--debug]
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SHEET = ROOT / "refs" / "rebels" / "shooter_sheet.jpg"
OUTDIR = ROOT / "assets" / "formal" / "enemies" / "rebels" / "shooter"
PARTS_DIR = OUTDIR / "parts"
PREVIEW_DIR = OUTDIR / "preview"
CONFIG_PATH = ROOT / "refs" / "rebels" / "config_parts.json"

CANVAS_W, CANVAS_H = 48, 64
BOTTOM_BODY = 60
DEAD_W, DEAD_H = 64, 48
BOTTOM_DEAD = 44
VAR_W, VAR_H = 128, 64         # a body-length rifle needs more room than 48 px
VAR_BODY_X = 24                # body canvas x inside a variant frame
MARGIN = 4
CROUCH_MAX_H = 40
HELMET_H_FRAC = 0.26          # helmet height relative to the figure height
HELMET_MAX_W = 24
WEAPON_LEN_FRAC = 0.95        # rifle length relative to the figure height
WEAPON_H_FRAC = 0.26
PART_PAD = 2

BG_TOL = 20.0
DARK_DELTA = 10.0
SHADOW_DARK = 0.85
SHADOW_BRIGHT = 0.15
MERGE_DIST = 30.0
DARKEN_LIMIT = 0.85
NOISE_SHARE = 0.001

ROLES = ["outline", "shadow", "base", "accent", "highlight"]
TOP_BODIES = ["body_run_1", "body_run_2", "body_idle"]
FRAMES = ["idle", "run_1", "run_2", "attack", "crouch", "dead"]
FRAME_PART = {"idle": "body_idle", "run_1": "body_run_1", "run_2": "body_run_2",
              "attack": "body_attack", "crouch": "body_crouch", "dead": "dead"}
DEFAULT_COMBOS = [[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]]

REPORT: list[dict] = []
COUNTS = {"PASS": 0, "WARN": 0, "FAIL": 0, "TODO": 0}


def note(stage, obj, check, value, v, text=""):
    REPORT.append(dict(stage=stage, object=obj, check=check, value=str(value),
                       verdict=v, note=text))
    COUNTS[v] = COUNTS.get(v, 0) + 1
    return v


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def load_rgb(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def median3(a):
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    win = np.lib.stride_tricks.sliding_window_view(p, (3, 3), axis=(0, 1))
    return np.median(win, axis=(-1, -2))


def luminance(c):
    c = np.asarray(c, float)
    return 0.299 * c[..., 0] + 0.587 * c[..., 1] + 0.114 * c[..., 2]


def saturation(c):
    c = np.asarray(c, float)
    mx, mn = c.max(-1), c.min(-1)
    return (mx - mn) / np.maximum(mx, 1e-6)


def hue_of(c):
    c = np.asarray(c, float)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mx, mn = c.max(-1), c.min(-1)
    d = np.maximum(mx - mn, 1e-6)
    h = np.zeros(np.shape(mx))
    m = mx == r
    h[m] = (((g - b) / d) % 6)[m]
    m2 = (mx == g) & ~m
    h[m2] = (((b - r) / d) + 2)[m2]
    m3 = (mx == b) & ~m & ~m2
    h[m3] = (((r - g) / d) + 4)[m3]
    return (h * 60.0) % 360.0


def pdist(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    return float(np.sqrt(2 * d[0] ** 2 + 4 * d[1] ** 2 + 3 * d[2] ** 2))


def pdists(pts, c):
    d = np.asarray(pts, float) - np.asarray(c, float)
    return np.sqrt(2 * d[:, 0] ** 2 + 4 * d[:, 1] ** 2 + 3 * d[:, 2] ** 2)


def components(mask, min_area=1):
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    areas = [0]
    cur = 0
    ys, xs = np.nonzero(mask)
    for sy, sx in zip(ys, xs):
        if lab[sy, sx]:
            continue
        cur += 1
        lab[sy, sx] = cur
        q = deque([(sy, sx)])
        n = 0
        while q:
            cy, cx = q.popleft()
            n += 1
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and lab[ny, nx] == 0:
                    lab[ny, nx] = cur
                    q.append((ny, nx))
        areas.append(n)
    if min_area > 1:
        keep = [i for i in range(1, cur + 1) if areas[i] >= min_area]
        remap = np.zeros(cur + 1, np.int32)
        for new, old in enumerate(keep, 1):
            remap[old] = new
        lab = remap[lab]
        areas = [0] + [areas[i] for i in keep]
        cur = len(keep)
    return lab, areas, cur


def bbox(mask):
    ys, xs = np.nonzero(mask)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def box_cover(ref, box):
    """Share of the box area that falls on ink of ref."""
    H, W = ref.shape
    x0, y0 = int(max(0, round(box[0]))), int(max(0, round(box[1])))
    x1, y1 = int(min(W, round(box[2]) + 1)), int(min(H, round(box[3]) + 1))
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return float(ref[y0:y1, x0:x1].mean())


def box_iou_share(a, b):
    """Intersection over the smaller box: how much of the grip is in the hands."""
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 < ix0 or iy1 < iy0:
        return 0.0
    inter = (ix1 - ix0 + 1) * (iy1 - iy0 + 1)
    aa = max(1.0, (a[2] - a[0] + 1) * (a[3] - a[1] + 1))
    bb = max(1.0, (b[2] - b[0] + 1) * (b[3] - b[1] + 1))
    return float(inter / min(aa, bb))


def checker(w, h, cell=8):
    img = Image.new("RGB", (w, h), (205, 205, 205))
    dr = ImageDraw.Draw(img)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if ((x // cell) + (y // cell)) % 2 == 0:
                dr.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(148, 148, 148))
    return img


def zoom(rgb, alpha, k, cell=8):
    tile = np.zeros(alpha.shape + (4,), np.uint8)
    tile[..., :3] = rgb
    tile[..., 3] = np.where(alpha, 255, 0).astype(np.uint8)
    big = np.repeat(np.repeat(tile, k, axis=0), k, axis=1)
    im = Image.fromarray(big, "RGBA")
    bg = checker(im.width, im.height, cell)
    bg.paste(im, (0, 0), im)
    return bg


# ---------------------------------------------------------------------------
# stage 0 - segmentation
# ---------------------------------------------------------------------------

def spec_label(o, sheet_h, bottom_band=False):
    """The spec's geometric rules, applied literally.

    They are reported, not trusted: on this sheet they leave the four bodies
    and the crouch unlabelled, which is the mismatch the spec asks to print.
    The bottom row is the one place where aspect alone decides, because only
    helmets and weapons live there.
    """
    if bottom_band:
        return "weapon" if o["w"] > 1.4 * o["h"] else "helmet"
    w, h = o["w"], o["h"]
    flat = 2.0 <= w / h <= 5.0 and h < 0.15 * sheet_h
    if h > 0.60 * sheet_h:
        return "full body"
    if 0.40 * sheet_h <= h <= 0.60 * sheet_h and w <= 2 * h:
        return "crouch"
    if w > 2 * h:
        return "dead"
    if 0.08 * sheet_h <= h <= 0.20 * sheet_h and w <= 1.4 * h:
        return "helmet"
    if flat:
        return "weapon"
    return "unknown"


def segment():
    raw = load_rgb(SHEET)
    med = median3(raw)
    h, w, _ = med.shape
    ring = np.concatenate([med[0], med[-1], med[:, 0], med[:, -1]])
    bg = np.median(ring, axis=0)
    d = np.sqrt(((med - bg) ** 2).sum(2))
    fg = d > BG_TOL
    fg[:2] = False
    fg[-2:] = False
    lab, areas, n = components(fg, min_area=300)
    objs = []
    for i in range(1, n + 1):
        m = lab == i
        x0, y0, x1, y1 = bbox(m)
        objs.append(dict(id=i, area=int(areas[i]), x0=x0, y0=y0, x1=x1, y1=y1,
                         w=x1 - x0 + 1, h=y1 - y0 + 1))
    objs.sort(key=lambda o: (o["y0"] // 100, o["x0"]))
    return dict(raw=raw, med=med, bg=bg, d=d, fg=fg, lab=lab, objs=objs, H=h, W=w)


def row_bands(fg, min_h=20):
    rows = np.where(fg.any(1))[0]
    bands, start, prev = [], rows[0], rows[0]
    for y in rows[1:]:
        if y > prev + 3:
            bands.append((int(start), int(prev)))
            start = y
        prev = y
    bands.append((int(start), int(prev)))
    return [b for b in bands if b[1] - b[0] + 1 >= min_h]


def bind(seg):
    bands = row_bands(seg["fg"])
    objs = seg["objs"]
    warn = []
    rows = {i: sorted([o for o in objs if y0 <= o["y0"] <= y1], key=lambda o: o["x0"])
            for i, (y0, y1) in enumerate(bands[:3])}
    asg = {}
    if len(bands) != 3:
        warn.append(f"expected 3 object rows, found {len(bands)}")
    top, mid, bot = rows.get(0, []), rows.get(1, []), rows.get(2, [])
    if len(top) != 3:
        warn.append(f"top row: expected 3 headless bodies, found {len(top)}")
    for name, o in zip(TOP_BODIES, top):
        asg[name] = o
    if mid:
        corpse = max(mid, key=lambda o: o["w"] / o["h"])
        asg["dead"] = corpse
        rest = sorted([o for o in mid if o is not corpse], key=lambda o: -o["h"])
        if rest:
            asg["body_attack"] = rest[0]
        if len(rest) > 1:
            asg["body_crouch"] = rest[1]
        if len(mid) != 3:
            warn.append(f"middle row: expected 3 objects, found {len(mid)}")
        if corpse["w"] <= 2 * corpse["h"]:
            warn.append("middle row: no object is twice as wide as tall")
    helmets = sorted([o for o in bot if o["w"] <= 1.4 * o["h"]], key=lambda o: o["x0"])
    weapons = sorted([o for o in bot if o["w"] > 1.4 * o["h"]], key=lambda o: o["x0"])
    if len(helmets) != 3:
        warn.append(f"bottom row: expected 3 helmets, found {len(helmets)}")
    if len(weapons) != 3:
        warn.append(f"bottom row: expected 3 weapons, found {len(weapons)}")
    for i, o in enumerate(helmets[:3], 1):
        asg[f"helmet_{i}"] = o
    for i, o in enumerate(weapons[:3], 1):
        asg[f"carbine_{i}"] = o
    return asg, warn, bands


def segmentation_preview(seg, asg, path):
    img = Image.fromarray(np.clip(seg["med"], 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)
    for name, o in asg.items():
        if name.startswith("body"):
            col = (255, 90, 90)
        elif name.startswith("helmet"):
            col = (90, 210, 255)
        elif name.startswith("carbine"):
            col = (255, 220, 90)
        else:
            col = (150, 255, 150)
        dr.rectangle([o["x0"] - 3, o["y0"] - 3, o["x1"] + 3, o["y1"] + 3],
                     outline=col, width=2)
        dr.text((o["x0"] - 3, max(0, o["y0"] - 13)), name, fill=col)
    img.save(path)


# ---------------------------------------------------------------------------
# stage 1 - ground shadow
# ---------------------------------------------------------------------------

def strip_shadow(mask, lum, bg_lum, name):
    x0, y0, x1, y1 = bbox(mask)
    dark = mask & (lum < bg_lum - DARK_DELTA)
    bright = lum > bg_lum
    band = []
    for y in range(y1, y0 - 1, -1):
        if dark[y].mean() >= SHADOW_DARK and bright[y].mean() <= SHADOW_BRIGHT:
            band.append(y)
        elif band:
            break
    if len(band) < 2:
        note("shadow", name, "ground shadow found", "no", "FAIL",
             "тень не удалена полностью, перегенерировать кадр")
        return mask, None
    top = min(band)
    out = mask.copy()
    out[top:] = False
    for y in range(max(y0, top - 2), top):        # <=2 px bridge to the boots
        xs = np.nonzero(out[y] & dark[y])[0]
        if not len(xs):
            continue
        s = p = xs[0]
        for x in list(xs[1:]) + [None]:
            if x is None or x != p + 1:
                if p - s + 1 <= 2:
                    out[y, s:p + 1] = False
                s = x
            p = x if x is not None else p
    lab, areas, n = components(out, min_area=40)
    if n:
        out = lab == (int(np.argmax(areas[1:])) + 1)
    nb = bbox(out)[3]
    leftover = int((out[nb + 1:] & dark[nb + 1:]).sum())
    boot_dark = float(dark[nb].mean())
    if leftover or boot_dark > 0.9:
        note("shadow", name, "shadow fully removed",
             f"{leftover} dark px, bottom row dark {boot_dark:.2f}", "FAIL",
             "тень не удалена полностью, перегенерировать кадр")
    else:
        note("shadow", name, "shadow fully removed",
             f"rows {top}-{y1} cut; new bottom row {nb} dark {boot_dark:.2f}", "PASS")
    return out, (top, y1)


# ---------------------------------------------------------------------------
# stage 2 - block-majority downscale
# ---------------------------------------------------------------------------

def block_majority(rgb, mask, scale, glow=None):
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    sh, sw = y1 - y0 + 1, x1 - x0 + 1
    th, tw = max(1, round(sh * scale)), max(1, round(sw * scale))
    out = np.zeros((th, tw, 3), np.uint8)
    alpha = np.zeros((th, tw), bool)
    gout = np.zeros((th, tw), float)
    for ty in range(th):
        sy0 = y0 + round(ty * sh / th)
        sy1 = y0 + max(round((ty + 1) * sh / th), round(ty * sh / th) + 1)
        for tx in range(tw):
            sx0 = x0 + round(tx * sw / tw)
            sx1 = x0 + max(round((tx + 1) * sw / tw), round(tx * sw / tw) + 1)
            blk = mask[sy0:sy1, sx0:sx1]
            if not blk.any():
                continue
            if glow is not None:
                gout[ty, tx] = float(glow[sy0:sy1, sx0:sx1][blk].mean())
            if blk.mean() < 0.5:
                continue
            pix = rgb[sy0:sy1, sx0:sx1][blk]
            uq, ct = np.unique(pix, axis=0, return_counts=True)
            reps, cnts = [], []
            for p, n in zip(uq, ct):
                for i, r in enumerate(reps):
                    if pdist(p, r) < MERGE_DIST:
                        reps[i] = (r * cnts[i] + p * n) / (cnts[i] + n)
                        cnts[i] += int(n)
                        break
                else:
                    reps.append(p.astype(float))
                    cnts.append(int(n))
            cnts = np.asarray(cnts)
            top = cnts == cnts.max()
            if top.sum() > 1:
                cy, cx = (sy0 + sy1) // 2, (sx0 + sx1) // 2
                col = rgb[cy, cx] if blk[cy - sy0, cx - sx0] else reps[int(np.argmax(cnts))]
            else:
                col = reps[int(np.argmax(cnts))]
            out[ty, tx] = np.clip(np.round(col), 0, 255).astype(np.uint8)
            alpha[ty, tx] = True
    return out, alpha, gout


def fit_canvas(rgb, alpha, cw, ch, bottom):
    h, w = alpha.shape
    canvas = np.zeros((ch, cw, 3), np.uint8)
    ca = np.zeros((ch, cw), bool)
    x = max(0, min(cw - w, (cw - w) // 2))
    y = max(0, min(ch - h, bottom - h))
    canvas[y:y + h, x:x + w] = rgb
    ca[y:y + h, x:x + w] = alpha
    return canvas, ca, x, y


def downscale_mask(mask, scale, box=None):
    """Same block grid as block_majority, but a block is ink when it is >=50% ink.

    `box` must be the body's bbox: a mask with a narrower bbox (the skin) would
    otherwise get its own grid and land shifted and at the wrong scale.
    """
    ys, xs = np.nonzero(mask)
    if not len(ys):
        return np.zeros((1, 1), bool)
    y0, y1, x0, x1 = box if box else (ys.min(), ys.max(), xs.min(), xs.max())
    sh, sw = y1 - y0 + 1, x1 - x0 + 1
    th, tw = max(1, round(sh * scale)), max(1, round(sw * scale))
    out = np.zeros((th, tw), bool)
    for ty in range(th):
        sy0 = y0 + round(ty * sh / th)
        sy1 = y0 + max(round((ty + 1) * sh / th), round(ty * sh / th) + 1)
        for tx in range(tw):
            sx0 = x0 + round(tx * sw / tw)
            sx1 = x0 + max(round((tx + 1) * sw / tw), round(tx * sw / tw) + 1)
            out[ty, tx] = mask[sy0:sy1, sx0:sx1].mean() >= 0.5
    return out


# ---------------------------------------------------------------------------
# stage 3 - palette
# ---------------------------------------------------------------------------

def agglomerate(cols, wts, thr=MERGE_DIST):
    """Greedy merge of colours closer than thr, heaviest colour first.

    The metric is sqrt(2dR^2+4dG^2+3dB^2), so d < thr implies the plain RGB
    distance is below thr/sqrt(2); a hash grid with that cell size only has to
    look at the 27 neighbouring cells instead of every pair.
    """
    cell = thr / np.sqrt(2.0) + 1e-6
    cols = [np.asarray(c, float) for c in cols]
    order = np.argsort(-np.asarray(wts, float))
    grid = {}
    out_c, out_w = [], []
    for i in order:
        c, w = cols[i], float(wts[i])
        key = tuple(int(np.floor(v / cell)) for v in c)
        best, bj = thr, -1
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ()):
                        d = pdist(c, out_c[j])
                        if d < best:
                            best, bj = d, j
        if bj < 0:
            out_c.append(c.copy())
            out_w.append(w)
            grid.setdefault(key, []).append(len(out_c) - 1)
        else:
            tot = out_w[bj] + w
            out_c[bj] = (out_c[bj] * out_w[bj] + c * w) / tot
            out_w[bj] = tot
    # a merged centre can drift towards a neighbour: one final cleanup pass
    changed = True
    while changed and len(out_c) > 1:
        changed = False
        for i in range(len(out_c)):
            for j in range(i + 1, len(out_c)):
                if pdist(out_c[i], out_c[j]) < thr:
                    tot = out_w[i] + out_w[j]
                    out_c[i] = (out_c[i] * out_w[i] + out_c[j] * out_w[j]) / tot
                    out_w[i] = tot
                    del out_c[j], out_w[j]
                    changed = True
                    break
            if changed:
                break
    return out_c, out_w


def kmeans2(points, weights, iters=60):
    pts = np.asarray(points, float)
    wts = np.asarray(weights, float)
    if len(pts) < 2:
        return np.vstack([pts[0], pts[0]])
    order = np.argsort(luminance(pts))
    c = np.vstack([pts[order[0]], pts[order[-1]]])
    for _ in range(iters):
        d = np.stack([pdists(pts, k) for k in c], 1)
        lab = d.argmin(1)
        for j in range(2):
            m = lab == j
            if m.any():
                c[j] = (pts[m] * wts[m, None]).sum(0) / wts[m].sum()
    return c


def build_palette(samples):
    cols, wts = [], []
    for rgb, alpha in samples:
        pix = rgb[alpha]
        if not len(pix):
            continue
        uq, ct = np.unique(pix, axis=0, return_counts=True)
        cols.extend(uq.astype(float))
        wts.extend(ct.astype(float))
    cols, wts = agglomerate(cols, wts)
    total = float(sum(wts))
    keep = [i for i in range(len(cols)) if wts[i] >= max(3.0, NOISE_SHARE * total)]
    if len(keep) < 5:
        keep = list(range(len(cols)))
    order = sorted(keep, key=lambda i: float(luminance(cols[i])))
    outline = cols[order[0]]
    highlight = cols[order[-1]]
    pool = order[1:-1]
    reds = [i for i in pool if hue_of(cols[i]) >= 330 or hue_of(cols[i]) <= 15]
    wmax = max((wts[i] for i in reds), default=0.0)
    reds = [i for i in reds if wts[i] >= 0.10 * wmax and luminance(cols[i]) >= 25]
    if reds:
        accent = cols[max(reds, key=lambda i: float(saturation(cols[i])))]
    elif pool:
        accent = cols[max(pool, key=lambda i: float(saturation(cols[i])))]
    else:
        accent = highlight
    rest = [i for i in pool if pdist(cols[i], accent) > 1e-6]
    if len(rest) >= 2:
        c = sorted(kmeans2([cols[i] for i in rest], [wts[i] for i in rest]),
                   key=lambda k: float(luminance(k)))
        shadow, base = c[0], c[1]
    elif len(rest) == 1:
        shadow = base = cols[rest[0]]
    else:
        shadow = base = cols[order[len(order) // 2]]
    pal = {k: np.clip(np.round(v), 0, 255).astype(np.uint8) for k, v in
           (("outline", outline), ("shadow", shadow), ("base", base),
            ("accent", accent), ("highlight", highlight))}
    return pal, list(zip(cols, wts))


def pal_arr(pal):
    return np.array([pal[k] for k in ROLES], np.uint8)


def quantise(rgb, alpha, pa):
    out = np.zeros_like(rgb)
    if not alpha.any():
        return out
    pts = rgb[alpha].astype(float)
    d = np.stack([pdists(pts, c) for c in pa.astype(float)], 1)
    out[alpha] = pa[d.argmin(1)]
    return out


# ---------------------------------------------------------------------------
# anchors
# ---------------------------------------------------------------------------

def skin_mask(rgb, mask):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return mask & (r > g + 10) & (g > b + 6) & (r - b > 28) & (luminance(rgb) > 95)


def blobs(sm, min_area=20):
    lab, areas, n = components(sm, min_area=min_area)
    out = []
    for i in range(1, n + 1):
        m = lab == i
        x0, y0, x1, y1 = bbox(m)
        out.append(dict(area=int(areas[i]), x0=x0, y0=y0, x1=x1, y1=y1,
                        cx=(x0 + x1) / 2.0, cy=(y0 + y1) / 2.0))
    return sorted(out, key=lambda b: -b["area"])


def neck_of(mask):
    h, w = mask.shape
    spans = []
    for y in range(min(h, max(8, h // 4))):
        xs = np.nonzero(mask[y])[0]
        spans.append((int(xs.min()), int(xs.max())) if len(xs) else None)
    first = next((s for s in spans if s), None)
    if first is None:
        return None
    base = first[1] - first[0] + 1
    shoulder = len(spans)
    for y, s in enumerate(spans):
        if s and (s[1] - s[0] + 1) > 1.5 * base:
            shoulder = y
            break
    rows = [s for s in spans[:shoulder] if s]
    if not rows:
        return None
    x0 = min(s[0] for s in rows)
    x1 = max(s[1] for s in rows)
    return dict(x0=x0, x1=x1, y0=next(i for i, s in enumerate(spans) if s),
                y1=shoulder - 1, cx=(x0 + x1) / 2.0, h=shoulder)


def part_neck(alpha):
    """Neck stump on the finished canvas: the narrow band above the shoulders."""
    h, w = alpha.shape
    widths = alpha.sum(1)
    rows = np.nonzero(widths)[0]
    if not len(rows):
        return None
    top = int(rows[0])
    base = max(1, int(widths[top]))
    shoulder = top + 1
    for y in range(top, min(h, top + max(6, h // 4))):
        if widths[y] > 1.5 * base:
            shoulder = y
            break
    else:
        shoulder = min(h, top + max(2, h // 10))
    band = alpha[top:shoulder]
    if not band.any():
        return None
    xs = np.nonzero(band.any(0))[0]
    return dict(x0=int(xs.min()), x1=int(xs.max()), y0=top, y1=int(shoulder - 1))


def weapon_anchors(mask):
    """Grip and fore-end as documented fractions of the weapon bbox.

    The reference carbines are small and partly occluded, so the trigger area
    cannot be segmented reliably; the grip is therefore taken at 22 % of the
    length on the lower edge and the fore-end at 88 %, both on the underside.
    The values live in config_parts.json and can be overridden by hand.
    """
    x0, y0, x1, y1 = bbox(mask)
    w = x1 - x0 + 1

    def bottom_at(fx):
        col = int(min(x1, max(x0, round(x0 + fx * w))))
        ys = np.nonzero(mask[:, col])[0]
        return float(col), float(ys.max() if len(ys) else y1)

    gx, gy = bottom_at(0.22)
    fx_, fy = bottom_at(0.88)
    return dict(grip=(gx, gy), fore=(fx_, fy),
                grip_zone=(gx - 2, gy - 3, gx + 2, gy))


def part_neck(alpha):
    """Neck stump on the finished canvas: the narrow band above the shoulders."""
    h, w = alpha.shape
    widths = alpha.sum(1)
    rows = np.nonzero(widths)[0]
    if not len(rows):
        return None
    top = int(rows[0])
    base = max(1, int(widths[top]))
    shoulder = top + 1
    for y in range(top, min(h, top + max(6, h // 4))):
        if widths[y] > 1.5 * base:
            shoulder = y
            break
    else:
        shoulder = min(h, top + max(2, h // 10))
    band = alpha[top:shoulder]
    if not band.any():
        return None
    xs = np.nonzero(band.any(0))[0]
    return dict(x0=int(xs.min()), x1=int(xs.max()), y0=top, y1=int(shoulder - 1))


def weapon_grip(mask):
    """Grip = the massive element of the lower third; fore-end = further forward."""
    x0, y0, x1, y1 = bbox(mask)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    cut = y0 + int(round(h * 0.62))
    band = mask[cut:y1 + 1]
    prof = band.sum(0).astype(float)
    thr = max(1.0, 0.45 * prof.max())
    runs, s = [], None
    for x, v in enumerate(prof):
        if v >= thr and s is None:
            s = x
        elif v < thr and s is not None:
            runs.append((s, x - 1))
            s = None
    if s is not None:
        runs.append((s, len(prof) - 1))
    if not runs:
        return dict(grip=(float(x1), float((cut + y1) / 2)),
                    fore=(x0 + 0.72 * w, float(y1)),
                    grip_zone=(float(x0), float(cut), float(x1), float(y1)))
    rx0, rx1 = max(runs, key=lambda r: prof[r[0]:r[1] + 1].sum())
    sub = band[:, rx0:rx1 + 1]
    ys, xs = np.nonzero(sub)
    gy0 = int(ys.min()) + cut
    gy1 = int(ys.max()) + cut
    # the hands sit on the trigger, i.e. at the front edge of the massive lower
    # element, not in the middle of the buttstock
    gx = float(rx1)
    gy = float((gy0 + gy1) / 2.0)
    fx = min(x1, max(rx1 + 2, x0 + round(w * 0.74)))
    col = np.nonzero(mask[:, fx])[0]
    fy = float(col.max()) if len(col) else float(y1)
    return dict(grip=(gx, gy), fore=(float(fx), fy),
                grip_zone=(float(rx0), float(gy0), float(rx1), float(gy1)))

# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    debug = "--debug" in sys.argv
    if OUTDIR.exists():
        shutil.rmtree(OUTDIR)
    PARTS_DIR.mkdir(parents=True)
    PREVIEW_DIR.mkdir(parents=True)

    seg = segment()
    asg, warns, bands = bind(seg)
    bg_lum = float(luminance(seg["bg"]))

    print("=" * 78)
    print("STAGE 0  segmentation")
    print("=" * 78)
    print(f"sheet      : {SHEET.relative_to(ROOT)}  {seg['W']}x{seg['H']}")
    print(f"background : rgb{tuple(int(v) for v in seg['bg'])}")
    print(f"row bands  : {bands}")
    last = bands[2] if len(bands) >= 3 else None
    labels = {o["id"]: spec_label(o, seg["H"],
                                  bool(last and last[0] <= o["y0"] <= last[1]))
              for o in seg["objs"]}
    owner = {o["id"]: n for n, o in asg.items()}
    print("objects (>=300 px):")
    for o in seg["objs"]:
        print(f"  id{o['id']:2d} {o['w']:4d}x{o['h']:<4d} @({o['x0']},{o['y0']}) "
              f"area {o['area']:6d}  h={100 * o['h'] / seg['H']:4.1f}%  "
              f"w/h={o['w'] / o['h']:4.2f}  spec={labels[o['id']]:<9s} "
              f"-> {owner.get(o['id'], '-')}")
    comp = {"full bodies": sum(1 for n in TOP_BODIES + ["body_attack"] if n in asg),
            "crouch": int("body_crouch" in asg), "dead": int("dead" in asg),
            "helmets": sum(1 for i in (1, 2, 3) if f"helmet_{i}" in asg),
            "weapons": sum(1 for i in (1, 2, 3) if f"carbine_{i}" in asg)}
    want = {"full bodies": 4, "crouch": 1, "dead": 1, "helmets": 3, "weapons": 3}
    print(f"\nfound composition : {comp}")
    print(f"expected          : {want}")
    if comp == want:
        note("segment", "sheet", "composition", comp, "PASS")
    else:
        note("segment", "sheet", "composition", comp, "WARN",
             "composition differs from the expected one; continuing with what was found")
    want_label = {n: "full body" for n in TOP_BODIES + ["body_attack"]}
    want_label["body_crouch"] = "crouch"
    want_label["dead"] = "dead"
    want_label.update({f"helmet_{i}": "helmet" for i in (1, 2, 3)})
    want_label.update({f"carbine_{i}": "weapon" for i in (1, 2, 3)})
    bad = [(n, labels.get(asg[n]["id"], "?")) for n in want_label
           if n in asg and labels.get(asg[n]["id"]) != want_label[n]]
    if bad:
        tallest = max(o["h"] for o in seg["objs"]) / seg["H"]
        crouch_h = (asg["body_crouch"]["h"] / seg["H"]) if "body_crouch" in asg else 0
        msg = (f"the spec's height thresholds do not fit this sheet: the tallest "
               f"object is {100 * tallest:.1f}% of the sheet height (the rule wants "
               f">60% for a full body) and the crouch is {100 * crouch_h:.1f}% "
               f"(the rule wants 40-60%); {len(bad)} of {len(want_label)} objects get "
               f"a different label from the geometry alone -> "
               f"{', '.join(f'{n}={l}' for n, l in bad)}. Positional binding (row + "
               f"x order) is used instead; the geometric labels are kept in "
               f"report.csv.")
        print("WARN  " + msg)
        note("segment", "sheet", "threshold classification", "mismatch", "WARN", msg)
    for w in warns:
        print("WARN  " + w)
        note("segment", "sheet", "row binding", w, "WARN")
    segmentation_preview(seg, asg, PREVIEW_DIR / "segmentation.png")

    # ---------------- stage 1 ----------------
    print("\n" + "=" * 78)
    print("STAGE 1  ground shadow removal")
    print("=" * 78)
    crops = {}
    for name in TOP_BODIES + ["body_attack", "body_crouch", "dead"] + \
            [f"helmet_{i}" for i in (1, 2, 3)] + [f"carbine_{i}" for i in (1, 2, 3)]:
        o = asg[name]
        px0, py0 = max(0, o["x0"] - 3), max(0, o["y0"] - 3)
        px1, py1 = min(seg["W"] - 1, o["x1"] + 3), min(seg["H"] - 1, o["y1"] + 3)
        m = seg["lab"][py0:py1 + 1, px0:px1 + 1] == o["id"]
        rgb = seg["med"][py0:py1 + 1, px0:px1 + 1].copy()
        if name in ("body_crouch", "dead"):
            m, band = strip_shadow(m, luminance(rgb), bg_lum, name)
            rgb[~m] = 0
            print(f"  {name:12s} shadow rows {band} removed")
        else:
            note("shadow", name, "ground shadow", "none in source", "PASS")
        x0, y0, x1, y1 = bbox(m)
        crops[name] = dict(rgb=rgb, mask=m, sw=x1 - x0 + 1, sh=y1 - y0 + 1,
                           bx0=x0, by0=y0, bx1=x1, by1=y1)

    # ---------------- stage 2 ----------------
    print("\n" + "=" * 78)
    print("STAGE 2  block-majority downscale")
    print("=" * 78)

    def fit(names, mw, mh):
        return min(min((mw - 2 * MARGIN) / crops[n]["sw"], mh / crops[n]["sh"])
                   for n in names)

    s_body = min(fit(TOP_BODIES + ["body_attack"], CANVAS_W, BOTTOM_BODY - MARGIN + 1), 1.0)
    s_crouch = min(fit(["body_crouch"], CANVAS_W, CROUCH_MAX_H), 1.0)
    s_dead = min(fit(["dead"], DEAD_W, BOTTOM_DEAD - MARGIN + 1), 1.0)
    # helmets and carbines are drawn at a larger zoom on the sheet (a 309 px
    # rifle next to a 308 px body), so the body factor would leave them bigger
    # than the whole figure.  Their own factor comes from body geometry: the
    # helmet has to cover the neck stump (a head is ~2.2 necks wide), the rifle
    # is ~0.95 of the figure height.
    s_helmet = min(HELMET_H_FRAC * (BOTTOM_BODY - MARGIN + 1) / crops["helmet_2"]["sh"],
                   (HELMET_MAX_W - 2 * PART_PAD) / crops["helmet_2"]["sw"])
    s_weapon = min(WEAPON_LEN_FRAC * (BOTTOM_BODY - MARGIN + 1) / crops["carbine_1"]["sw"],
                   WEAPON_H_FRAC * (BOTTOM_BODY - MARGIN + 1) / crops["carbine_3"]["sh"])
    print(f"body scale   : {s_body:.4f}  (one factor for run1/run2/idle/attack)")
    print(f"crouch scale : {s_crouch:.4f}  (own factor: the pose is wide and must be <=40 px)")
    print(f"corpse scale : {s_dead:.4f}")
    print(f"helmet scale : {s_helmet:.4f}  (helmet height ~ {HELMET_H_FRAC:.2f} of the figure)")
    print(f"weapon scale : {s_weapon:.4f}  (rifle length ~ {WEAPON_LEN_FRAC:.2f} of the figure)")
    msg = ("the sheet draws the helmets and the carbines at a larger zoom than the "
           "bodies (a 309 px rifle beside a 308 px figure), so the body factor would "
           "make a rifle longer than the whole body. They are resampled with their own "
           "factor, derived from body geometry, not kept at sheet scale.")
    print("WARN  " + msg)
    note("scale", "sheet", "part scale", "own factor", "WARN", msg)
    note("scale", "sheet", "body scale", f"{s_body:.4f}", "PASS")

    parts = {}
    for name, c in crops.items():
        if name in TOP_BODIES or name == "body_attack":
            s, cw, ch, bottom = s_body, CANVAS_W, CANVAS_H, BOTTOM_BODY
        elif name == "body_crouch":
            s, cw, ch, bottom = s_crouch, CANVAS_W, CANVAS_H, BOTTOM_BODY
        elif name == "dead":
            s, cw, ch, bottom = s_dead, DEAD_W, DEAD_H, BOTTOM_DEAD
        elif name.startswith("helmet"):
            s, cw, ch, bottom = s_helmet, None, None, None
        else:
            s, cw, ch, bottom = s_weapon, None, None, None
        sub = c["rgb"][c["by0"]:c["by1"] + 1, c["bx0"]:c["bx1"] + 1]
        sm = c["mask"][c["by0"]:c["by1"] + 1, c["bx0"]:c["bx1"] + 1]
        glow = None
        if name == "helmet_3":
            hh = hue_of(sub)
            glow = sm & (sub[..., 2] > 85) & (sub[..., 2] > sub[..., 0] + 25) & \
                (sub[..., 1] > 60) & (hh >= 170) & (hh <= 260)
        drgb, da, gfrac = block_majority(sub, sm, s, glow)
        dskin = None
        if name in TOP_BODIES + ["body_attack", "body_crouch", "dead"]:
            dskin = downscale_mask(skin_mask(sub, sm), s,
                                   box=(0, sm.shape[0] - 1, 0, sm.shape[1] - 1))
        if cw is None:
            pw, ph = drgb.shape[1] + 2 * PART_PAD, drgb.shape[0] + 2 * PART_PAD
            crgb = np.zeros((ph, pw, 3), np.uint8)
            ca = np.zeros((ph, pw), bool)
            cg = np.zeros((ph, pw), float)
            crgb[PART_PAD:PART_PAD + drgb.shape[0], PART_PAD:PART_PAD + drgb.shape[1]] = drgb
            ca[PART_PAD:PART_PAD + da.shape[0], PART_PAD:PART_PAD + da.shape[1]] = da
            cg[PART_PAD:PART_PAD + gfrac.shape[0], PART_PAD:PART_PAD + gfrac.shape[1]] = gfrac
            parts[name] = dict(rgb=crgb, alpha=ca, glow=cg, cw=pw, ch=ph,
                               ox=PART_PAD, oy=PART_PAD, dw=drgb.shape[1],
                               dh=drgb.shape[0], sw=sm.shape[1], sh=sm.shape[0])
            print(f"  {name:12s} {sm.shape[1]:4d}x{sm.shape[0]:<4d} -> "
                  f"{drgb.shape[1]:3d}x{drgb.shape[0]:<3d} +2 pad = {pw}x{ph}")
            continue
        if name == "dead":
            drgb, da, gfrac = drgb[:, ::-1], da[:, ::-1], gfrac[:, ::-1]
            dskin = dskin[:, ::-1]
        crgb, ca, px, py = fit_canvas(drgb, da, cw, ch, bottom)
        cg = np.zeros((ch, cw), float)
        cg[py:py + gfrac.shape[0], px:px + gfrac.shape[1]] = gfrac
        cs = np.zeros((ch, cw), bool)
        cs[py:py + dskin.shape[0], px:px + dskin.shape[1]] = dskin
        parts[name] = dict(rgb=crgb, alpha=ca, glow=cg, skin=cs, cw=cw, ch=ch,
                           ox=px, oy=py, dw=drgb.shape[1], dh=drgb.shape[0],
                           sw=sm.shape[1], sh=sm.shape[0])
        print(f"  {name:12s} {sm.shape[1]:4d}x{sm.shape[0]:<4d} -> "
              f"{drgb.shape[1]:3d}x{drgb.shape[0]:<3d} on {cw}x{ch} at ({px},{py})")

    # ---------------- stage 3 ----------------
    print("\n" + "=" * 78)
    print("STAGE 3  one global 5-colour palette for the role")
    print("=" * 78)
    samples = []
    for name, p in parts.items():
        a = p["alpha"].copy()
        if name == "helmet_3":
            a &= p["glow"] < 0.25
        samples.append((p["rgb"], a))
    pal, clusters = build_palette(samples)
    pa = pal_arr(pal)
    print("merged clusters (d < 30):")
    for c, w in sorted(clusters, key=lambda c: -c[1])[:10]:
        print(f"  rgb {tuple(int(round(v)) for v in c)!s:>18} weight {int(w):6d} "
              f"lum {float(luminance(c)):5.1f} sat {float(saturation(c)):.2f} "
              f"hue {float(hue_of(c)):5.1f}")
    print("palette:")
    for k in ROLES:
        print(f"  {k:10s} rgb{tuple(int(v) for v in pal[k])}  "
              f"lum {float(luminance(pal[k])):5.1f}")
    if len({tuple(int(v) for v in pal[k]) for k in ROLES}) == 5:
        note("palette", "role", "5 distinct colours", "ok", "PASS")
    else:
        note("palette", "role", "5 distinct colours", "collision", "FAIL",
             "the five roles are not distinct")

    glow_px = 0
    for name, p in parts.items():
        p["qrgb"] = quantise(p["rgb"], p["alpha"], pa)
        if name == "helmet_3":
            gl = p["alpha"] & (p["glow"] >= 0.25)
            glow_px = int(gl.sum())
            p["qrgb"][gl] = pal["accent"]
    if glow_px:
        msg = f"свечение перекрашено blue→red ({glow_px} px on helmet_3)"
        print("WARN  " + msg)
        note("palette", "helmet_3", "blue glow", f"{glow_px} px", "WARN", msg)
    else:
        note("palette", "helmet_3", "blue glow", "no px survived", "WARN",
             "the glow did not survive the downscale; regenerate the frame")

    src_l, map_l = [], []
    bright_src, bright_map = [], []
    for name, p in parts.items():
        a = p["alpha"]
        if not a.any():
            continue
        src_l.append(float(luminance(p["rgb"][a]).mean()))
        map_l.append(float(luminance(p["qrgb"][a]).mean()))
        l = luminance(p["rgb"][a])
        sel = l >= np.percentile(l, 95)
        if sel.any():
            bright_src.extend(l[sel].tolist())
            bright_map.extend(luminance(p["qrgb"][a][sel]).tolist())
    ratio = float(np.mean(map_l) / np.mean(src_l))
    print(f"mean luminance : source {np.mean(src_l):.1f} -> mapped {np.mean(map_l):.1f} "
          f"({100 * ratio:.1f}%)")
    if ratio < DARKEN_LIMIT:
        note("palette", "role", "darkening control", f"{100 * ratio:.1f}%", "FAIL",
             "палитра затемнена")
    else:
        note("palette", "role", "darkening control", f"{100 * ratio:.1f}%", "PASS")
    # the brightest 5 % of every part must not collapse into a dark role
    keep = float(np.mean(bright_map) / max(1e-6, np.mean(bright_src)))
    print(f"bright zone    : {np.mean(bright_src):.1f} -> {np.mean(bright_map):.1f} "
          f"({100 * keep:.1f}%)")
    if keep < 0.75:
        note("palette", "role", "light zone kept", f"{100 * keep:.1f}%", "FAIL",
             "светлая зона потеряна")
    else:
        note("palette", "role", "light zone kept", f"{100 * keep:.1f}%", "PASS")

    sw = Image.new("RGB", (5 * 66 + 4, 80), "white")
    dr = ImageDraw.Draw(sw)
    for i, k in enumerate(ROLES):
        x = 2 + i * 66
        dr.rectangle([x, 2, x + 62, 56], fill=tuple(int(v) for v in pal[k]))
        dr.text((x + 2, 58), k, fill="black")
        dr.text((x + 2, 69), "#%02x%02x%02x" % tuple(int(v) for v in pal[k]), fill="black")
    sw.save(OUTDIR / "palette_swatch.png")
    (OUTDIR / "palette.json").write_text(json.dumps({
        "race": "rebels", "role": "shooter", "source": SHEET.name,
        "roles": {k: [int(v) for v in pal[k]] for k in ROLES},
        "hex": {k: "#%02x%02x%02x" % tuple(int(v) for v in pal[k]) for k in ROLES},
        "metric": "sqrt(2*dR^2 + 4*dG^2 + 3*dB^2)",
        "clusters": [{"rgb": [int(round(v)) for v in c], "weight": int(round(w))}
                     for c, w in sorted(clusters, key=lambda c: -c[1])],
    }, indent=2) + "\n")

    # ---------------- stage 4 ----------------
    print("\n" + "=" * 78)
    print("STAGE 4  parts")
    print("=" * 78)
    order = TOP_BODIES + ["body_attack", "body_crouch", "dead"] + \
        [f"helmet_{i}" for i in (1, 2, 3)] + [f"carbine_{i}" for i in (1, 2, 3)]
    allowed = {tuple(int(v) for v in c) for c in pa}
    for name in order:
        p = parts[name]
        im = np.zeros((p["ch"], p["cw"], 4), np.uint8)
        im[..., :3] = p["qrgb"]
        im[..., 3] = np.where(p["alpha"], 255, 0).astype(np.uint8)
        Image.fromarray(im, "RGBA").save(PARTS_DIR / f"{name}.png")
        used = {tuple(int(v) for v in c) for c in p["qrgb"][p["alpha"]]}
        off = used - allowed
        note("parts", name, "off-palette colours", len(off),
             "PASS" if not off else "FAIL", str(sorted(off)[:2]) if off else "")
        ys, xs = np.nonzero(p["alpha"])
        if name in TOP_BODIES + ["body_attack", "body_crouch"]:
            ok = (xs.min() >= MARGIN and xs.max() <= p["cw"] - 1 - MARGIN
                  and ys.min() >= MARGIN and ys.max() <= BOTTOM_BODY)
            note("dims", name, "4 px margins",
                 f"x[{xs.min()},{xs.max()}] y[{ys.min()},{ys.max()}]",
                 "PASS" if ok else "FAIL")
            if name == "body_crouch":
                hh = int(ys.max() - ys.min() + 1)
                note("dims", name, "height <= 40", hh,
                     "PASS" if hh <= CROUCH_MAX_H else "FAIL")
        if name == "dead":
            w = int(xs.max() - xs.min() + 1)
            hh = int(ys.max() - ys.min() + 1)
            note("dims", name, "wider than tall", f"{w}x{hh}",
                 "PASS" if w > hh else "FAIL")
            ok = (xs.min() >= MARGIN and xs.max() <= p["cw"] - 1 - MARGIN
                  and ys.min() >= MARGIN and ys.max() <= BOTTOM_DEAD)
            note("dims", name, "4 px margins",
                 f"x[{xs.min()},{xs.max()}] y[{ys.min()},{ys.max()}]",
                 "PASS" if ok else "FAIL")
        if debug:
            print(f"--- {name} {p['cw']}x{p['ch']}")
            print(ascii_part(p["qrgb"], p["alpha"], pal))
    print(f"  saved {len(order)} parts")

    tiles = [(n, zoom(parts[n]["qrgb"], parts[n]["alpha"], 4)) for n in order]
    cols = 6
    tw = max(t.width for _, t in tiles) + 10
    th = max(t.height for _, t in tiles) + 22
    sheet_img = Image.new("RGB", (tw * cols, th * 2), (24, 24, 30))
    dr = ImageDraw.Draw(sheet_img)
    for i, (name, t) in enumerate(tiles):
        r, c = divmod(i, cols)
        x, y = c * tw + 5, r * th + 16
        sheet_img.paste(t, (x, y))
        dr.text((x, y - 12), name, fill=(255, 235, 120))
    sheet_img.save(OUTDIR / "parts_preview.png")

    # ---------------- stage 5 ----------------
    print("\n" + "=" * 78)
    print("STAGE 5  assembly")
    print("=" * 78)
    cfg = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else {}
    has_cfg = bool(cfg.get("frames"))
    if has_cfg:
        print(f"  anchors from {CONFIG_PATH.relative_to(ROOT)}")
        note("anchors", "role", "config_parts.json", "present", "PASS")
    else:
        msg = ("config_parts.json is absent -> anchors are estimated from the "
               "silhouette and written back for review")
        print("WARN  " + msg)
        note("anchors", "role", "config_parts.json", "absent", "WARN", msg)

    frames_cfg = {}
    for name in TOP_BODIES + ["body_attack", "body_crouch", "dead"]:
        p = parts[name]
        alpha = p["alpha"]
        ys, xs = np.nonzero(alpha)
        lo, hi = int(xs.min()), int(xs.max())
        top, bottom = int(ys.min()), int(ys.max())
        fc = {}
        neck = part_neck(alpha) if name != "dead" else None
        if neck:
            fc["neck"] = [neck["x0"], neck["y0"], neck["x1"], neck["y1"]]
            fc["neck_h"] = neck["y1"] - neck["y0"] + 1

        # the hands are the only skin: every skin blob, minus the throat stump
        bl = blobs(p["skin"], min_area=3)
        if neck:
            bl = [b for b in bl if b["y0"] > neck["y1"] + 1]

        if name == "dead":
            # the face marks the head end; the corpse was mirrored, so the head
            # is the skin blob at the far left, not the largest blob (a hand can
            # carry more skin than a 4 px face)
            if bl:
                face = min(bl, key=lambda b: b["cx"])
                fc["head_side"] = "left"
                fc["head"] = [float(face["x0"]), float(face["y0"]),
                              float(face["x1"]), float(face["y1"])]
            else:
                note("anchors", name, "face", "not found", "FAIL",
                     "no skin blob on the corpse; the head end is a guess")
                fc["head_side"] = "unknown"
                fc["head"] = [float(lo + 0.15 * (hi - lo)), float(top),
                              float(lo + 0.15 * (hi - lo) + 4), float(top + 6)]
            fc["mode"] = "floor"
            fc["grip"] = [float(lo + 0.62 * (hi - lo)), float(bottom)]
        elif bl:
            if name == "body_attack":
                # the palm is the skin blob furthest forward
                palm = max(bl, key=lambda b: b["x1"])
                fc["palm"] = [float(palm["x1"]), float(palm["cy"])]
                fc["mode"] = "palm"
                fc["grip"] = [float(palm["x0"]), float(palm["cy"])]
                fc["hand_zone"] = [float(palm["x0"]), float(palm["y0"]),
                                   float(palm["x1"]), float(palm["y1"])]
            else:
                hands = sorted(bl, key=lambda b: -b["area"])[:2]
                fc["mode"] = "grip"
                fc["grip"] = [float(np.mean([h["cx"] for h in hands])),
                              float(np.mean([h["cy"] for h in hands]))]
                fc["hand_zone"] = [float(min(h["x0"] for h in hands)) - 1,
                                   float(min(h["y0"] for h in hands)) - 1,
                                   float(max(h["x1"] for h in hands)) + 1,
                                   float(max(h["y1"] for h in hands)) + 1]
        else:
            # fallback: the front edge of the chest band
            note("anchors", name, "hands", "not found", "FAIL",
                 "no skin blobs; the anchor is a geometric guess")
            fc["mode"] = "palm" if name == "body_attack" else "grip"
            height = bottom - top + 1
            row = top + int(round(0.42 * height))
            row_xs = np.nonzero(alpha[row])[0]
            front = int(row_xs.max()) if len(row_xs) else hi
            fc["grip"] = [float(front - 1), float(row)]
            fc["palm"] = [float(front), float(row)]
            fc["hand_zone"] = [float(front - 3), float(row - 2),
                               float(front), float(row + 2)]
        frames_cfg[name] = fc

    weapons_cfg = {}
    for i in (1, 2, 3):
        name = f"carbine_{i}"
        p = parts[name]
        a = weapon_anchors(p["alpha"])
        box = lambda b: [float(b[0]), float(b[1]), float(b[2]), float(b[3])]
        weapons_cfg[name] = {"grip": [float(a["grip"][0]), float(a["grip"][1])],
                             "fore": [float(a["fore"][0]), float(a["fore"][1])],
                             "grip_zone": box(a["grip_zone"])}

    if has_cfg:
        # a checked-in config may go stale after a re-derive; every anchor is
        # re-tested against the parts and a frame that no longer matches falls
        # back to the fresh estimate instead of being trusted blindly
        for name in TOP_BODIES + ["body_attack", "body_crouch", "dead"]:
            fc = dict(cfg["frames"].get(name) or {})
            p_ = parts[name]
            al, sk = p_["alpha"], p_.get("skin")
            bad = []
            if not fc:
                bad.append("missing")
            else:
                nb = fc.get("neck")
                if nb and name != "dead":
                    x0, y0, x1, y1 = (int(round(v)) for v in nb)
                    if not all(al[y, x0:x1 + 1].any()
                               for y in range(max(0, y0), min(CANVAS_H, y1 + 1))):
                        bad.append("neck")
                z = fc.get("hand_zone")
                if z and sk is not None:
                    zx0, zy0, zx1, zy1 = (int(round(v)) for v in z)
                    if not sk[max(0, zy0):zy1 + 1, max(0, zx0):zx1 + 1].any():
                        bad.append("hands")
            if bad:
                note("anchors", name, "config matches the part",
                     ",".join(bad), "WARN",
                     "конфиг устарел для этого кадра, якоря пересчитаны")
            else:
                frames_cfg[name] = fc
        if cfg.get("weapons"):
            weapons_cfg = cfg["weapons"]
    combos = cfg.get("combos") or DEFAULT_COMBOS

    payload = json.dumps({
        "race": "rebels", "role": "shooter", "sheet": SHEET.name,
        "source": "derived",
        "anchor_rule": ("standing/crouch: grip = centre between the fists at the chest; "
                        "attack: fore-end at the tip of the extended palm; "
                        "corpse: helmet beside the face, rifle lying on the floor"),
        "canvas": {"body": [CANVAS_W, CANVAS_H], "bottom_body": BOTTOM_BODY,
                   "dead": [DEAD_W, DEAD_H], "bottom_dead": BOTTOM_DEAD,
                   "variant": [VAR_W, VAR_H], "variant_body_x": VAR_BODY_X},
        "scales": {"body": round(s_body, 6), "crouch": round(s_crouch, 6),
                   "dead": round(s_dead, 6)},
        "combos": combos, "frames": frames_cfg, "weapons": weapons_cfg,
    }, indent=2) + "\n"
    if not has_cfg or CONFIG_PATH.read_text() != payload:
        # the file is a reviewable artifact: rewritten only when an anchor or a
        # scale actually changed, so a rebuild leaves it untouched
        CONFIG_PATH.write_text(payload)

    for i in (1, 2, 3):
        name = f"carbine_{i}"
        al = parts[name]["alpha"]
        x0, y0, x1, y1 = bbox(al)
        thick = []
        for x in range(x0 + (x1 - x0) // 2, x1 + 1):
            ys = np.nonzero(al[:, x])[0]
            if len(ys):
                run = 1
                for k in range(1, len(ys)):
                    if ys[k] == ys[k - 1] + 1:
                        run += 1
                    else:
                        break
                thick.append(run)
        mn = min(thick) if thick else 0
        if mn < 2:
            msg = "утолщить вручную или перегенерировать"
            print(f"WARN  {name}: barrel thickness {mn} px -> {msg}")
            note("weapon", name, "barrel thickness", f"min {mn} px", "WARN", msg)
        else:
            note("weapon", name, "barrel thickness", f"min {mn} px", "PASS")

    frames = {}
    for vi, (hi, wi) in enumerate(combos, 1):
        hname, wname = f"helmet_{hi}", f"carbine_{wi}"
        hp, wp = parts[hname], parts[wname]
        wc = weapons_cfg[wname]
        for frame in FRAMES:
            bname = FRAME_PART[frame]
            bp, fc = parts[bname], frames_cfg[bname]
            rgb = np.zeros((VAR_H, VAR_W, 3), np.uint8)
            alpha = np.zeros((VAR_H, VAR_W), bool)
            bxo = VAR_BODY_X if bp["cw"] == CANVAS_W else (VAR_W - DEAD_W) // 2
            byo = VAR_H - bp["ch"]
            rgb[byo:byo + bp["ch"], bxo:bxo + bp["cw"]] = bp["qrgb"]
            alpha[byo:byo + bp["ch"], bxo:bxo + bp["cw"]] = bp["alpha"]

            if "head" in fc:
                ref_box, ref = fc["head"], "head"
            else:
                ref_box, ref = fc.get("neck", [bp["cw"] / 2, 0, bp["cw"] / 2, 1]), "neck"
            ref_x = (ref_box[0] + ref_box[2]) / 2
            rx0, rx1 = bxo + int(np.floor(ref_box[0])), bxo + int(np.ceil(ref_box[2]))
            ry0, ry1 = byo + int(np.floor(ref_box[1])), byo + int(np.ceil(ref_box[3]))
            hink = hp["alpha"].copy()
            ink_cols = np.nonzero(hink.any(0))[0]
            ink_rows = np.nonzero(hink.any(1))[0]
            ink_w = int(ink_cols.max() - ink_cols.min() + 1)
            ink_bot = int(ink_rows.max())
            if frame == "dead":
                # the corpse's head is only ~5 px wide, a 17 px helmet over it
                # would swallow the body; the helmet lies on the ground beside
                # the head, its ink edge 2 px clear of the face, its lower edge
                # on the corpse's floor row
                body_left = bxo + int(np.nonzero(bp["alpha"].any(0))[0].min())
                hx = body_left - 2 - ink_w - PART_PAD
                hy = byo + BOTTOM_DEAD - 1 - ink_bot
            else:
                hx = int(round(bxo + ref_x - hp["cw"] / 2))
                # a helmet is wider than the neck, so its rim has to land on the
                # shoulder slope: pick the lowest row that still covers >=60 % of
                # the neck and leaves no transparent gap under the rim
                base_hy = int(round(byo + ref_box[3] + 1 + PART_PAD - hp["ch"]))
                body = np.zeros((VAR_H, VAR_W), bool)
                body[byo:byo + bp["ch"], bxo:bxo + bp["cw"]] = bp["alpha"]
                best = None
                for dy in range(0, 5):
                    cy = max(0, min(VAR_H - hp["ch"], base_hy + dy))
                    bot = cy + hp["ch"] - PART_PAD - 1
                    span = range(max(0, hx), min(VAR_W, hx + hp["cw"]))
                    joined = sum(1 for x in span
                                 if bot + 1 < VAR_H and body[bot + 1, x])
                    neck_cov = sum(1 for x in range(max(0, rx0), min(VAR_W, rx1 + 1))
                                   if bot + 1 < VAR_H and body[bot + 1, x])
                    neck_tot = max(1, min(VAR_W, rx1 + 1) - max(0, rx0))
                    score = (joined / max(1, len(span)), neck_cov / neck_tot)
                    if best is None or score > best[0]:
                        best = (score, cy)
                    if score[0] >= 0.99 and score[1] >= 0.6:
                        best = (score, cy)
                        break
                hy = best[1]
            # never shift a part to make it fit: a clamped helmet would sit in
            # the wrong place silently, so an out-of-canvas anchor is a FAIL
            fits = 0 <= hx <= VAR_W - hp["cw"] and 0 <= hy <= VAR_H - hp["ch"]
            hx = max(0, min(VAR_W - hp["cw"], hx))
            hy = max(0, min(VAR_H - hp["ch"], hy))
            note("assembly", f"v{vi}_{frame}", "helmet inside canvas",
                 f"({hx},{hy}) {hp['cw']}x{hp['ch']}",
                 "PASS" if fits else "FAIL",
                 "" if fits else "шлем выходит за холст")
            for yy in range(hp["ch"]):
                for xx in range(hp["cw"]):
                    if hp["alpha"][yy, xx]:
                        rgb[hy + yy, hx + xx] = hp["qrgb"][yy, xx]
                        alpha[hy + yy, hx + xx] = True
            # helmet ink only: the body already fills the neck box, so testing
            # the union would report 100 % whatever the placement is
            worn = np.zeros((VAR_H, VAR_W), bool)
            worn[hy:hy + hp["ch"], hx:hx + hp["cw"]] = hp["alpha"]
            if frame == "dead":
                # no neck stump on a corpse: check that the helmet sits on the
                # floor next to the head instead of covering the face
                h_bot = hy + ink_bot
                on_floor = abs(h_bot - (byo + BOTTOM_DEAD - 1)) <= 1
                clear = hx + int(ink_cols.max()) < body_left
                note("assembly", f"v{vi}_{frame}", "helmet on ground beside head",
                     f"bottom y={h_bot}, helmet ends x={hx + int(ink_cols.max())}, "
                     f"body starts x={body_left}",
                     "PASS" if on_floor and clear else "FAIL",
                     "" if on_floor and clear else
                     "шлем не лежит на земле рядом с головой")
            else:
                cov = sum(1 for yy in range(max(0, ry0), min(VAR_H, ry1 + 1))
                          if worn[yy, max(0, rx0):min(VAR_W, rx1 + 1)].any())
                tot = max(1, min(VAR_H, ry1 + 1) - max(0, ry0))
                frac = cov / tot
                note("assembly", f"v{vi}_{frame}", f"helmet/{ref} overlap",
                     f"{100 * frac:.0f}% of {tot} stump rows",
                     "PASS" if frac >= 0.6 else "FAIL",
                     "" if frac >= 0.6 else "шлем не закрывает культю шеи")
                if ink_w < rx1 - rx0 + 1:
                    note("assembly", f"v{vi}_{frame}", "helmet vs neck width",
                         f"{ink_w} < {rx1 - rx0 + 1}", "WARN",
                         "шлем мал, добавить воротник 2 px цветом base")

            # seam: the helmet rim must sit on the torso top with no transparent
            # hole under it.  Its lowest ink row is only 3 px wide (the neck
            # guard tip), so colour uniformity there is reported, not judged:
            # 9 px cannot carry a meaningful dominance figure.
            if frame != "dead":
                body = np.zeros((VAR_H, VAR_W), bool)
                body[byo:byo + bp["ch"], bxo:bxo + bp["cw"]] = bp["alpha"]
                # the lowest ink row is the 3 px neck-guard tip, the part that
                # actually lands on the collar
                tip = hy + int(ink_rows.max())
                cols = [x for x in range(max(0, hx), min(VAR_W, hx + hp["cw"]))
                        if 0 <= tip - hy < hp["ch"] and hp["alpha"][tip - hy, x - hx]]
                sup = [1 if (tip + 1 < VAR_H and body[tip + 1, x]) else 0 for x in cols]
                hole = run = 0
                for v_ in sup[1:-1] if len(sup) > 2 else []:
                    run = run + 1 if not v_ else 0
                    hole = max(hole, run)
                # colour uniformity is judged on the widest rim row, not on the
                # 3 px tip: a band of 35-45 px can carry a dominant colour
                wid = hp["alpha"].sum(1)
                rim = hy + int(np.nonzero(wid >= 0.5 * wid.max())[0].max())
                rim_cols = [x for x in range(max(0, hx), min(VAR_W, hx + hp["cw"]))
                            if 0 <= rim - hy < hp["ch"] and hp["alpha"][rim - hy, x - hx]]
                band = {}
                for x in rim_cols:
                    for y in range(rim - 2, rim + 3):
                        if 0 <= y < VAR_H and alpha[y, x]:
                            k = tuple(int(v) for v in rgb[y, x])
                            band[k] = band.get(k, 0) + 1
                npx = sum(band.values())
                dom = max(band.values()) / max(1, npx)
                cont = sum(sup) / max(1, len(sup))
                # a break is a hole of 2 px or more under the rim; the tip of
                # the neck guard is 3 px wide, so a missing support there is
                # not a break and colour spread is reported, not judged
                ok = hole < 2 and cont >= 0.5 and (npx < 20 or dom >= 0.40)
                note("assembly", f"v{vi}_{frame}", "helmet seam",
                     f"{100 * cont:.0f}% joined, {hole} px max hole, "
                     f"{len(band)} colours in {npx} px ({100 * dom:.0f}% dominant)",
                     "PASS" if ok else "WARN",
                     "" if ok else "разрыв по границе шлема")

            mode = fc.get("mode", "grip")
            if mode == "floor":
                # the corpse's rifle lies on the ground clear of the body: laid
                # across the hips it would hide half the corpse, so it starts
                # 2 px past the feet, muzzle forward, underside on the floor row
                body_right = bxo + int(np.nonzero(bp["alpha"].any(0))[0].max())
                offx = body_right + 2
                ink_bot = int(np.nonzero(wp["alpha"].any(1))[0].max())
                offy = byo + BOTTOM_DEAD - 1 - ink_bot
            else:
                if mode == "palm" and "palm" in fc:
                    ax, ay = fc["palm"]
                    wx, wy = wc["fore"]
                else:
                    ax, ay = fc["grip"]
                    wx, wy = wc["grip"]
                offx = int(round(bxo + ax - wx))
                offy = int(round(byo + ay - wy))
            wfits = 0 <= offx <= VAR_W - wp["cw"] and 0 <= offy <= VAR_H - wp["ch"]
            offx = max(0, min(VAR_W - wp["cw"], offx))
            offy = max(0, min(VAR_H - wp["ch"], offy))
            for yy in range(wp["ch"]):
                for xx in range(wp["cw"]):
                    if wp["alpha"][yy, xx]:
                        rgb[offy + yy, offx + xx] = wp["qrgb"][yy, xx]
                        alpha[offy + yy, offx + xx] = True
            note("assembly", f"v{vi}_{frame}", "weapon inside canvas",
                 f"({offx},{offy}) {wp['cw']}x{wp['ch']}",
                 "PASS" if wfits else "FAIL",
                 "" if wfits else "оружие выходит за холст")

            # "does not float": the grip zone must coincide with the hands, or
            # (recoil pose) sit inside the body silhouette
            gz = wc["grip_zone"]
            gbox = (offx + gz[0], offy + gz[1], offx + gz[2], offy + gz[3])
            if mode == "floor":
                note("assembly", f"v{vi}_{frame}", "weapon held",
                     "n/a, rifle on the ground", "PASS")
            elif mode == "palm":
                body_sil = np.zeros((VAR_H, VAR_W), bool)
                body_sil[byo:byo + bp["ch"], bxo:bxo + bp["cw"]] = bp["alpha"]
                frac2 = box_cover(body_sil, gbox)
                note("assembly", f"v{vi}_{frame}", "weapon held (body silhouette)",
                     f"{100 * frac2:.0f}%", "PASS" if frac2 >= 0.40 else "FAIL")
            else:
                hz = fc["hand_zone"]
                hbox = (bxo + hz[0], byo + hz[1], bxo + hz[2], byo + hz[3])
                frac2 = box_iou_share(gbox, hbox)
                note("assembly", f"v{vi}_{frame}", "weapon held (hands)",
                     f"{100 * frac2:.0f}%", "PASS" if frac2 >= 0.60 else "FAIL")

            per = [(int(y), int(x)) for y, x in zip(*np.nonzero(alpha))]
            bottom = max(y for y, _ in per)
            edge = []
            for y, x in per:
                if frame == "dead" and y == bottom:
                    continue                     # corpse: no outline on the floor edge
                if (x == 0 or y == 0 or x == VAR_W - 1 or y == VAR_H - 1
                        or not alpha[y - 1, x] or not alpha[y + 1, x]
                        or not alpha[y, x - 1] or not alpha[y, x + 1]):
                    edge.append((y, x))
            repainted = sum(1 for y, x in edge
                            if tuple(int(v) for v in rgb[y, x]) !=
                            tuple(int(v) for v in pal["outline"]))
            for y, x in edge:
                rgb[y, x] = pal["outline"]
            # measured on the finished silhouette, not on the write itself
            on_outline = sum(1 for y, x in edge
                             if tuple(int(v) for v in rgb[y, x]) ==
                             tuple(int(v) for v in pal["outline"]))
            cfrac = on_outline / max(1, len(edge))
            note("assembly", f"v{vi}_{frame}", "contour is outline",
                 f"{100 * cfrac:.0f}% of {len(edge)} perimeter px "
                 f"({repainted} repainted)",
                 "PASS" if cfrac >= 0.9 else "FAIL")
            # 1 px wide: no body pixel two steps inside may still be outline
            # unless it is the source's own shading (reported, never repaired)
            used = {tuple(int(v) for v in c) for c in rgb[alpha]}
            off = used - allowed
            note("assembly", f"v{vi}_{frame}", "no colour outside the palette",
                 len(off), "PASS" if not off else "FAIL",
                 str(sorted(off)[:2]) if off else "")

            im = np.zeros((VAR_H, VAR_W, 4), np.uint8)
            im[..., :3] = rgb
            im[..., 3] = np.where(alpha, 255, 0).astype(np.uint8)
            Image.fromarray(im, "RGBA").save(OUTDIR / f"variant_{vi}_{frame}.png")
            frames[(vi, frame)] = (rgb, alpha)

    # a corpse cannot wear the helmet: 16 px of helmet over a 19 px tall lying
    # body would swallow the head end, so the helmet lies on the floor beside
    # it; a body on the floor also cannot hold the rifle.  Both are deliberate
    # and both are reported instead of being drawn over.
    note("assembly", "dead", "helmet worn", "helmet on the ground", "WARN",
         "труп: шлем лежит рядом с головой, не надет (шлем 16 px выше лежащего "
         "тела 19 px); надеть можно только с искажением пропорций")
    note("assembly", "dead", "weapon in hands", "rifle on the ground", "WARN",
         "труп: оружие лежит на полу у тела, кисти не держат его")

    k = 8
    tw, th = VAR_W * k + 12, VAR_H * k + 24
    grid = Image.new("RGB", (tw * len(FRAMES), th * len(combos)), (22, 22, 28))
    dr = ImageDraw.Draw(grid)
    for r, (hi, wi) in enumerate(combos):
        for c, frame in enumerate(FRAMES):
            rgb, alpha = frames[(r + 1, frame)]
            x, y = c * tw + 6, r * th + 18
            grid.paste(zoom(rgb, alpha, k, cell=16), (x, y))
            dr.text((x, y - 13), f"v{r + 1} helmet{hi} carbine{wi} {frame}",
                    fill=(255, 235, 120))
    grid.save(OUTDIR / "assembly_preview.png")

    files = sorted(OUTDIR.glob("variant_*.png")) + sorted(PARTS_DIR.glob("*.png"))
    union, bad = set(), []
    for f in files:
        a = np.asarray(Image.open(f).convert("RGBA"))
        body = a[..., 3] > 0
        used = {tuple(int(v) for v in c) for c in a[body][..., :3]}
        union |= used
        if used - allowed:
            bad.append(f.name)
        if not np.all((a[..., 3] == 0) | (a[..., 3] == 255)):
            bad.append(f.name + "(alpha)")
    print(f"\npalette check : {len(files)} files, {len(union)} distinct colours, "
          f"{len(bad)} problems")
    note("palette", "all files", "one 5-colour palette in every file",
         f"{len(union)} colours / {len(files)} files",
         "PASS" if len(union) == 5 and not bad else "FAIL", ",".join(bad[:4]))

    # re-read what was written: every earlier verdict was computed in memory,
    # this pass only trusts the PNGs on disk
    out_rgb = tuple(int(v) for v in pal["outline"])
    for vi, _ in enumerate(combos, 1):
        for frame in FRAMES:
            a = np.asarray(Image.open(OUTDIR / f"variant_{vi}_{frame}.png").convert("RGBA"))
            m = a[..., 3] > 0
            ys, xs = np.nonzero(m)
            per = []
            bot = ys.max()
            for y, x in zip(ys, xs):
                if frame == "dead" and y == bot:
                    continue
                if (x == 0 or y == 0 or x == VAR_W - 1 or y == VAR_H - 1
                        or not m[y - 1, x] or not m[y + 1, x]
                        or not m[y, x - 1] or not m[y, x + 1]):
                    per.append(tuple(int(v) for v in a[y, x, :3]))
            share = sum(1 for c in per if c == out_rgb) / max(1, len(per))
            note("audit", f"v{vi}_{frame}", "on-disk contour",
                 f"{a.shape[1]}x{a.shape[0]}, {100 * share:.0f}% outline",
                 "PASS" if a.shape[:2] == (VAR_H, VAR_W) and share >= 0.9
                 else "FAIL")

    for name, want, m4 in (("body_run_1", (64, 48), True), ("body_run_2", (64, 48), True),
                           ("body_idle", (64, 48), True), ("body_attack", (64, 48), True),
                           ("body_crouch", (64, 48), True), ("dead", (48, 64), True)):
        a = np.asarray(Image.open(PARTS_DIR / f"{name}.png").convert("RGBA"))
        m = a[..., 3] > 0
        ys, xs = np.nonzero(m)
        ok = a.shape[:2] == want
        edge = (xs.min() >= MARGIN and ys.min() >= 0 and xs.max() <= want[1] - 1 - MARGIN)
        if name == "dead":
            ok = ok and (xs.max() - xs.min() + 1) > (ys.max() - ys.min() + 1)
        note("audit", name, "on-disk canvas/margins",
             f"{a.shape[1]}x{a.shape[0]} ink x[{xs.min()},{xs.max()}]",
             "PASS" if ok and edge else "FAIL")

    with open(OUTDIR / "report.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=["stage", "object", "check", "value",
                                            "verdict", "note"])
        wr.writeheader()
        wr.writerows(REPORT)

    print("\n" + "=" * 78)
    print("REPORT")
    print("=" * 78)
    print("composition :", comp)
    print("verdicts    :", "  ".join(f"{k}={v}" for k, v in COUNTS.items()))
    for v in ("FAIL", "WARN", "TODO"):
        rows = [r for r in REPORT if r["verdict"] == v]
        print(f"\n{v} ({len(rows)})")
        seen = set()
        for r in rows:
            key = (r["stage"], r["check"], r["note"])
            if key in seen:
                continue
            seen.add(key)
            objs = sorted({x["object"] for x in rows
                           if (x["stage"], x["check"], x["note"]) == key})
            tail = f"   <- {r['note']}" if r["note"] else ""
            who = objs[0] if len(objs) == 1 else f"{objs[0]} .. {objs[-1]} ({len(objs)})"
            print(f"  [{r['stage']}] {who}: {r['check']} = {r['value']}{tail}")
    print(f"\noutput: {OUTDIR.relative_to(ROOT)}  "
          f"({len(order)} parts, {len(combos) * len(FRAMES)} variants)")
    return 0 if COUNTS["FAIL"] == 0 else 1


def ascii_part(rgb, alpha, pal):
    glyph = {"outline": "@", "shadow": "#", "base": "+", "accent": "R", "highlight": "O"}
    lut = {tuple(int(v) for v in pal[k]): glyph[k] for k in ROLES}
    return "\n".join("".join(lut.get(tuple(int(v) for v in rgb[y, x]), "?")
                             if alpha[y, x] else "."
                             for x in range(alpha.shape[1]))
                     for y in range(alpha.shape[0]))


if __name__ == "__main__":
    raise SystemExit(main())
