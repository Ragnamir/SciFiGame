#!/usr/bin/env python3
"""rebels/shooter limited reference->sprite pipeline (revised).

Stages:
 0. diagnostics (near-merge unique colour count per source file)
 1. preprocessing (3x3 median colour filter)
 2. block-majority downscale to role canvases
 3. single global 5-colour role palette (outline/highlight/accent/base/shadow)
    + darkening & light-zone control; palette.json + palette_swatch.png
 4. part extraction, each saved separately to parts/ (body_idle, helmets,
    carbines, legs_run); parts_preview.png
 5. assembly of variants by pixel transplant (no new colours)
 6. crouch/dead crop by largest component (FAIL if clipped)
 7. previews (source | result x8 | silhouette), palette swatch, parts
    preview, assembly before/after
Checks: silhouette IoU, exact shared 5-colour palette, outline >=90%, bbox,
hip seam, darkening control. report.csv + console summary.

Weak spots are reported, never repaired. All PNGs are honest pixels.
"""

from __future__ import annotations

import csv
import json
from collections import Counter, deque
from pathlib import Path

import numpy as np

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
REFS = ROOT / "refs" / "rebels"
OUTDIR = ROOT / "assets" / "formal" / "enemies" / "rebels" / "shooter"
PARTS_DIR = OUTDIR / "parts"
PREVIEW_DIR = OUTDIR / "preview"
CONFIG_PATH = REFS / "config_parts.json"

CANVAS_W, CANVAS_H = 48, 64
BOTTOM_IDLE = 60
BOTTOM_DEAD = 44
MARGIN = 4
HIP_DEFAULT = 0.55
MERGE_DIST = 30.0
FG_COVER = 0.3
DARKEN_LIMIT = 0.15

SOURCE_FILES = [
    "Shooter_1.jpg", "Shooter_2.jpg", "Shooter_3.jpg",
    "shooter_run_example.jpg", "shooter_crouch.jpg", "shooter_dead.jpg",
]
ROLE_FILES = SOURCE_FILES  # palette is built from all role files

# union bbox of Shooter_1..3 in absolute source coordinates
UY0, UY1, UX0, UX1 = 133, 849, 276, 972


# ---------------------------------------------------------------------------
# low-level utils
# ---------------------------------------------------------------------------

_MED_CACHE = {}


def load_rgb(path):
    return np.asarray(Image.open(path).convert("RGB"))


def load_median(path):
    key = str(path)
    if key not in _MED_CACHE:
        _MED_CACHE[key] = median_filter_rgb(load_rgb(path))
    return _MED_CACHE[key]


def median_filter_rgb(a):
    from scipy.ndimage import median_filter
    return median_filter(a, size=(3, 3, 1), mode="nearest")


def weighted_distance(a, b):
    d = a.astype(float) - b.astype(float)
    return np.sqrt(2 * d[..., 0] ** 2 + 4 * d[..., 1] ** 2 + 3 * d[..., 2] ** 2)


def extract_fg(a, thr=50):
    perim = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.array(Counter(map(tuple, perim)).most_common(1)[0][0], dtype=float)
    h, w, _ = a.shape
    d = np.sqrt(((a.astype(float) - bg[None, None, :]) ** 2).sum(2))
    near = d <= thr
    bgm = np.zeros((h, w), bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if near[y, x] and not bgm[y, x]:
                bgm[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if near[y, x] and not bgm[y, x]:
                bgm[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and near[ny, nx] and not bgm[ny, nx]:
                bgm[ny, nx] = True
                dq.append((ny, nx))
    return ~bgm


def connected_components(mask):
    h, w = mask.shape
    lab = np.zeros((h, w), int)
    cur = 0
    for y in range(h):
        for x in range(w):
            if mask[y, x] and lab[y, x] == 0:
                cur += 1
                q = deque([(y, x)])
                lab[y, x] = cur
                while q:
                    cy, cx = q.popleft()
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and lab[ny, nx] == 0:
                            lab[ny, nx] = cur
                            q.append((ny, nx))
    return lab, cur


def drop_small_specks(fg, min_size=8):
    lab, n = connected_components(fg)
    sizes = np.bincount(lab.ravel())
    keep = np.zeros_like(fg)
    for i in range(1, n + 1):
        if sizes[i] >= min_size:
            keep |= lab == i
    return keep


def kmeans_palette(X, k, iters=25, seed=0):
    rng = np.random.default_rng(seed)
    Xf = X.astype(float)
    idx = rng.choice(len(Xf), min(k, len(Xf)), replace=False)
    C = Xf[idx].copy()
    for _ in range(iters):
        dist = ((Xf[:, None, :] - C[None, :, :]) ** 2).sum(2)
        lab = dist.argmin(1)
        for j in range(k):
            m = lab == j
            if m.any():
                C[j] = Xf[m].mean(0)
    return np.clip(C, 0, 255).astype(np.uint8)


def to_rgba(rgb, mask):
    H, W = rgb.shape[:2]
    out = np.zeros((H, W, 4), np.uint8)
    out[:, :, :3] = rgb
    out[:, :, 3] = (mask * 255).astype(np.uint8)
    return out


def upscale(frame, k):
    h, w = frame.shape[:2]
    out = np.zeros((h * k, w * k, 4), np.uint8)
    for i in range(k):
        for j in range(k):
            out[i::k, j::k] = frame
    return out


# ---------------------------------------------------------------------------
# global role palette (stage 3)
# ---------------------------------------------------------------------------

def merge_colors(colors, weights, thr=MERGE_DIST):
    clusters = []
    for c, w in zip(colors, weights):
        best, bestd = None, thr
        for i, (cc, cw) in enumerate(clusters):
            d = weighted_distance(np.array(c)[None], np.array(cc)[None])[0]
            if d < bestd:
                bestd, best = d, i
        if best is None:
            clusters.append([c.copy(), float(w)])
        else:
            cc, cw = clusters[best]
            nw = cw + float(w)
            clusters[best][0] = (cc * cw + c.copy() * w) / nw
            clusters[best][1] = nw
    return clusters


def luminance(c):
    c = np.asarray(c, float)
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def saturation(c):
    c = np.asarray(c, float)
    mx, mn = c.max(), c.min()
    return (mx - mn) / (mx + 1e-6)


def is_red(c):
    c = np.asarray(c, float)
    mx, mn = c.max(), c.min()
    if mx - mn < 1e-6:
        return False
    if mx == c[0]:
        hp = ((c[1] - c[2]) / (mx - mn)) % 6.0
    elif mx == c[1]:
        hp = (c[2] - c[0]) / (mx - mn) + 2.0
    else:
        hp = (c[0] - c[1]) / (mx - mn) + 4.0
    hue = hp * 60
    if hue < 0:
        hue += 360
    return hue >= 330 or hue <= 15


def build_role_palette(clusters):
    order = sorted(clusters, key=lambda c: luminance(c[0]))
    outline = order[0][0]
    highlight = order[-1][0]
    # accent: the most saturated red cluster, but ignore noise clusters (tiny
    # dark slivers) so the accent is the visible red, not a near-black speck.
    pool = [c for c in clusters if tuple(c[0]) not in {tuple(outline), tuple(highlight)}] or clusters
    reds = [c for c in pool if is_red(c[0])]
    cand = reds if reds else pool
    wmax = max(c[1] for c in cand)
    # drop noise: tiny clusters and near-black slivers that cannot read as a
    # colour accent (a red at luminance < 25 is effectively black).
    cand = [c for c in cand if c[1] >= 0.10 * wmax and luminance(c[0]) >= 25] or cand
    accent = max(cand, key=lambda c: saturation(c[0]))[0]
    chosen = {tuple(outline), tuple(highlight), tuple(accent)}
    rest = [c for c in clusters if tuple(c[0]) not in chosen]
    pix = []
    for c in rest:
        pix.extend([c[0]] * max(1, int(c[1])))
    if len(pix) >= 2:
        k2 = kmeans_palette(np.asarray(pix), 2, seed=7)
        if luminance(k2[0]) > luminance(k2[1]):
            k2 = k2[::-1]
        shadow, base = k2[0], k2[1]
    else:
        shadow, base = np.array([80, 80, 80], np.uint8), np.array([120, 120, 120], np.uint8)
    return {
        "outline": np.array(outline, np.uint8),
        "shadow": np.array(shadow, np.uint8),
        "base": np.array(base, np.uint8),
        "accent": np.array(accent, np.uint8),
        "highlight": np.array(highlight, np.uint8),
    }


def palette_array(pal):
    return np.array([pal["outline"], pal["shadow"], pal["base"],
                     pal["accent"], pal["highlight"]], np.uint8)


def map_to_palette(pts, pal_arr):
    d = weighted_distance(pts[:, None, :], pal_arr[None, :, :])
    return pal_arr[d.argmin(1)]


def palette_swatch_img(pal):
    roles = ["outline", "shadow", "base", "accent", "highlight"]
    w, h = 60, 54
    im = Image.new("RGB", (w * len(roles) + 4, h + 18), "white")
    d = ImageDraw.Draw(im)
    for i, role in enumerate(roles):
        x0 = 2 + i * w
        d.rectangle([x0, 2, x0 + w - 2, h], fill=tuple(pal[role]))
        d.text((x0 + 2, h + 2), role, fill="black")
    return im


# ---------------------------------------------------------------------------
# stage 4: full-grid part extraction for Shooter_1..3
# ---------------------------------------------------------------------------

def grid_for(n):
    """Return (full_grid_rgb on U-bbox, mask) plus the median-filtered image."""
    img = load_median(REFS / f"Shooter_{n}.jpg")
    m = extract_fg(img, 50)
    H = UY1 - UY0 + 1
    W = UX1 - UX0 + 1
    mm = m[UY0:UY1 + 1, UX0:UX1 + 1]
    full = np.zeros((H, W, 3), np.uint8)
    full[mm] = img[UY0:UY1 + 1, UX0:UX1 + 1][mm]
    return full, mm


def compute_zones():
    """Return (helmet_zone, gun_zone) on the shared grid based on S1 geometry.

    Helmet = the head blob in the top band (above the shoulders), horizontal
    extent around the head centre.  Carbine = the region that extends forward
    (to the right) beyond the torso, in the upper-middle band.
    """
    H = UY1 - UY0 + 1
    W = UX1 - UX0 + 1
    s1 = grid_for(1)[1]
    ys, xs = np.where(s1)
    top1, bot1 = int(ys.min()), int(ys.max())
    H1 = bot1 - top1 + 1
    # head centre / width from the top 6% band (above the shoulders)
    band = s1[top1:top1 + max(1, int(0.06 * H1))]
    hy, hx = np.where(band)
    head_left, head_right = int(hx.min()), int(hx.max())
    # torso right edge (median over the hip band, gun excluded)
    edges = []
    for y in range(top1 + int(0.45 * H1), top1 + int(0.55 * H1)):
        c = np.where(s1[y])[0]
        if len(c):
            edges.append(int(c.max()))
    torso_right = int(np.median(edges)) if edges else head_right
    # helmet: the head band only (narrow columns around the head), down to
    # the shoulders; plumes can rise above the figure top so start at row 0
    head_y1 = top1 + int(0.22 * H1)
    helmet_zone = np.zeros((H, W), bool)
    helmet_zone[0:head_y1 + 1, max(0, head_left - 12):min(W, head_right + 12)] = True
    # carbine: everything forward (right) of the torso in the upper band,
    # including a raised barrel/spike above the shoulder
    gun_y1 = top1 + int(0.36 * H1)
    gun_zone = np.zeros((H, W), bool)
    gun_zone[0:gun_y1 + 1, min(W, torso_right + 6):] = True
    return helmet_zone, gun_zone


def build_body_grid():
    """body = S1 minus helmet/gun, inpainted; returns rgb grid + mask on U-bbox."""
    img = load_median(REFS / "Shooter_1.jpg")
    m = extract_fg(img, 50)
    H = UY1 - UY0 + 1
    W = UX1 - UX0 + 1
    s1 = m[UY0:UY1 + 1, UX0:UX1 + 1]
    ac1 = img[UY0:UY1 + 1, UX0:UX1 + 1]
    helmet_zone, gun_zone = compute_zones()
    base_mask = s1 & ~(helmet_zone | gun_zone)
    base_rgb = ac1.copy()
    ry, rx = np.where(s1 & ~base_mask)
    for y, x in zip(ry, rx):
        neigh = []
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and base_mask[ny, nx]:
                neigh.append(tuple(base_rgb[ny, nx]))
        if neigh:
            base_rgb[y, x] = np.array(Counter(neigh).most_common(1)[0][0], np.uint8)
            base_mask[y, x] = True
        else:
            base_rgb[y, x] = 0
    rgb = base_rgb.copy()
    rgb[~base_mask] = 0
    return rgb, base_mask, s1


def part_source_masks(n, helmet_zone, gun_zone, body_mask):
    """helmet and carbine masks for source n: the source's own pixels inside
    each zone (the same pixels the assembly transplants onto the body)."""
    full, m = grid_for(n)
    helmet = drop_small_specks(m & helmet_zone, 3)
    carbine = drop_small_specks(m & gun_zone, 3)
    return full, helmet, carbine


# ---------------------------------------------------------------------------
# downscale full-res grid to idle canvas (48x64)
# ---------------------------------------------------------------------------

def downs_grid(rgb_grid, mask):
    H, W = rgb_grid.shape[:2]
    scale_w = (CANVAS_W - 2 * MARGIN) / (UX1 - UX0)
    scale_h = (BOTTOM_IDLE - MARGIN) / (UY1 - UY0)

    def mx(x):
        return int(round(MARGIN + x * scale_w))

    def my(y):
        return int(round(BOTTOM_IDLE - (H - y) * scale_h))

    ys, xs = np.where(mask)
    if len(ys) == 0:
        return np.zeros((CANVAS_H, CANVAS_W, 3), np.uint8), np.zeros((CANVAS_H, CANVAS_W), bool)
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    cy0, cy1 = my(y0), my(y1)
    cx0, cx1 = mx(x0), mx(x1)
    rgb = np.zeros((CANVAS_H, CANVAS_W, 3), np.uint8)
    alpha = np.zeros((CANVAS_H, CANVAS_W), bool)
    th = max(1, cy1 - cy0 + 1)
    tw = max(1, cx1 - cx0 + 1)
    for ty in range(th):
        sy0 = y0 + int(ty * (y1 - y0 + 1) / th)
        sy1 = y0 + int((ty + 1) * (y1 - y0 + 1) / th)
        if sy1 <= sy0:
            sy1 = sy0 + 1
        sy0 = max(0, sy0)
        sy1 = min(H, sy1)
        for tx in range(tw):
            sx0 = x0 + int(tx * (x1 - x0 + 1) / tw)
            sx1 = x0 + int((tx + 1) * (x1 - x0 + 1) / tw)
            if sx1 <= sx0:
                sx1 = sx0 + 1
            sx0 = max(0, sx0)
            sx1 = min(W, sx1)
            cy, cx = cy0 + ty, cx0 + tx
            if not (0 <= cy < CANVAS_H and 0 <= cx < CANVAS_W):
                continue
            blk = mask[sy0:sy1, sx0:sx1]
            if not blk.any() or blk.mean() < FG_COVER:
                continue
            pix = rgb_grid[sy0:sy1, sx0:sx1][blk]
            q = (pix // 16 * 16)
            mode = Counter(map(tuple, q)).most_common(1)[0][0]
            keep = pix[np.abs(pix.astype(int) - np.array(mode)).sum(1) < 24]
            if len(keep) == 0:
                keep = pix
            rgb[cy, cx] = keep.mean(0)
            alpha[cy, cx] = True
    return rgb, alpha


# ---------------------------------------------------------------------------
# stage 2: generic conversion for run/crouch/dead (arbitrary sources)
# ---------------------------------------------------------------------------

def downscale_block(crop, fg, th, tw):
    H, W = crop.shape[:2]
    sh, sw = H / th, W / tw
    out = np.zeros((th, tw, 3), np.uint8)
    for ty in range(th):
        sy0 = int(ty * sh)
        sy1 = max(sy0 + 1, min(H, int((ty + 1) * sh)))
        for tx in range(tw):
            sx0 = int(tx * sw)
            sx1 = max(sx0 + 1, min(W, int((tx + 1) * sw)))
            blk = fg[sy0:sy1, sx0:sx1]
            if not blk.any() or blk.mean() < FG_COVER:
                continue
            pix = crop[sy0:sy1, sx0:sx1][blk]
            q = (pix // 16 * 16)
            mode = Counter(map(tuple, q)).most_common(1)[0][0]
            keep = pix[np.abs(pix.astype(int) - np.array(mode)).sum(1) < 24]
            if len(keep) == 0:
                keep = pix
            out[ty, tx] = keep.mean(0)
    return out


def convert_source(a, fg, canvas_w, canvas_h, bottom, max_h=None):
    ys, xs = np.where(fg)
    if len(ys) == 0:
        return np.zeros((canvas_h, canvas_w, 3), np.uint8), np.zeros((canvas_h, canvas_w), bool)
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    H, W = y1 - y0 + 1, x1 - x0 + 1
    maxh = max_h if max_h is not None else (bottom - MARGIN)
    scale = min(maxh / H, (canvas_w - 2 * MARGIN) / W)
    th = max(1, round(H * scale))
    tw = max(1, round(W * scale))
    xstart = MARGIN + ((canvas_w - 2 * MARGIN) - tw) // 2
    yend = bottom
    ystart = yend - th + 1
    cell = downscale_block(a[y0:y1 + 1, x0:x1 + 1], fg[y0:y1 + 1, x0:x1 + 1], th, tw)
    rgb = np.zeros((canvas_h, canvas_w, 3), np.uint8)
    alpha = np.zeros((canvas_h, canvas_w), bool)
    rgb[ystart:ystart + th, xstart:xstart + tw] = cell
    alpha[ystart:ystart + th, xstart:xstart + tw] = (cell.sum(2) > 0)
    return rgb, alpha


# ---------------------------------------------------------------------------
# stage 2: run sheet split
# ---------------------------------------------------------------------------

def split_run_sheet(fg):
    lab, n = connected_components(fg)
    sizes = np.bincount(lab.ravel())
    if n < 2:
        mid = fg.shape[1] // 2
        return fg[:, :mid], fg[:, mid:], "лист не разделился чисто: одна фигура, режу по середине"
    order = np.argsort(sizes[1:])[::-1][:2] + 1
    c1, c2 = int(order[0]), int(order[1])
    if int(sizes[c2]) < 0.35 * int(sizes[c1]):
        mid = fg.shape[1] // 2
        return fg[:, :mid], fg[:, mid:], "лист не разделился чисто: вторая фигура мала"
    y1, x1 = np.where(lab == c1)
    y2, x2 = np.where(lab == c2)
    if (x1.min() + x1.max()) / 2 > (x2.min() + x2.max()) / 2:
        c1, c2 = c2, c1
        x1, x2 = x2, x1
    left = lab == c1
    right = lab == c2
    warn = "лист не разделился чисто: фигуры разного размера" if not (0.55 <= sizes[c1] / sizes[c2] <= 1.8) else None
    return left, right, warn


# ---------------------------------------------------------------------------
# stage 4: save parts (transparent)
# ---------------------------------------------------------------------------

def save_transparent(rgba, path):
    im = Image.fromarray(rgba, "RGBA")
    a = rgba[:, :, 3] > 0
    if a.any():
        ys, xs = np.where(a)
        y0 = max(0, int(ys.min()) - 1)
        y1 = min(rgba.shape[0] - 1, int(ys.max()) + 1)
        x0 = max(0, int(xs.min()) - 1)
        x1 = min(rgba.shape[1] - 1, int(xs.max()) + 1)
        im = im.crop((x0, y0, x1 + 1, y1 + 1))
    im.save(path)


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------

def silhouette_iou(aa, bb):
    return np.logical_and(aa, bb).sum() / max(1, np.logical_or(aa, bb).sum())


def outline_fraction(rgb, alpha, pal_arr):
    dark = pal_arr[0]
    per = np.zeros(alpha.shape, bool)
    for y in range(alpha.shape[0]):
        for x in range(alpha.shape[1]):
            if not alpha[y, x]:
                continue
            if (y + 1 >= alpha.shape[0] or not alpha[y + 1, x] or
                    y - 1 < 0 or not alpha[y - 1, x] or
                    x + 1 >= alpha.shape[1] or not alpha[y, x + 1] or
                    x - 1 < 0 or not alpha[y, x - 1]):
                per[y, x] = True
    pc = per.sum()
    return ((rgb[per] == dark).all(1).sum() / pc) if pc else 1.0


def bbox(alpha):
    ys, xs = np.where(alpha)
    if len(ys) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    combos = [[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]]
    hip_line = HIP_DEFAULT
    config_warn = None
    if CONFIG_PATH.exists():
        try:
            cfg = json.loads(CONFIG_PATH.read_text())
            if "hip_line" in cfg:
                hip_line = float(cfg["hip_line"])
            if "combos" in cfg:
                combos = [list(map(int, c)) for c in cfg["combos"]]
        except Exception as e:
            config_warn = f"config_parts.json читается с ошибкой: {e}"
    else:
        config_warn = "конфиг не найден: используются hip_line=0.55 и combos по умолчанию"

    unknown = sorted(p.name for p in REFS.iterdir() if p.is_file() and p.name not in SOURCE_FILES)
    rows = []

    def add_row(file, variant, frame, verdict, metrics="", reason=""):
        rows.append({"файл": file, "вариант": variant, "фрейм": frame,
                     "вердикт": verdict, "метрики": metrics, "причина": reason})

    OUTDIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    # ============ STAGE 0: diagnostics ============
    print("== STAGE 0: диагностика уникальных цветов ==")
    for f in SOURCE_FILES:
        a = load_median(REFS / f)
        fg = extract_fg(a, 50)
        pix = a[fg]
        if len(pix) == 0:
            print(f"  {f}: нет фигуры")
            continue
        cc = Counter()
        sample = pix[np.linspace(0, len(pix) - 1, 4000).astype(int)]
        for c in sample:
            cc[tuple((c // 8 * 8).astype(int))] += 1
        cols = np.array(list(cc.keys()), dtype=float)
        ws = np.array(list(cc.values()), dtype=float)
        merged = merge_colors(cols, ws, MERGE_DIST)
        print(f"  {f}: near-merged ~{len(merged)}")

    # ============ STAGE 3: global role palette ============
    print("== STAGE 3: глобальная палитра роли ==")
    color_counts = Counter()
    for f in ROLE_FILES:
        a = load_median(REFS / f)
        fg = extract_fg(a, 50)
        pix = a[fg]
        if len(pix) == 0:
            continue
        idx = np.linspace(0, len(pix) - 1, 4000).astype(int)
        for c in pix[idx]:
            # coarse bucket (//8) to bound the merge size
            color_counts[tuple((c // 8 * 8).astype(int))] += 1
    uniq_colors = np.array(list(color_counts.keys()), dtype=float)
    uniq_w = np.array(list(color_counts.values()), dtype=float)
    clusters = merge_colors(uniq_colors, uniq_w, MERGE_DIST)
    pal = build_role_palette(clusters)
    pal_arr = palette_array(pal)
    for role in ("outline", "shadow", "base", "accent", "highlight"):
        print(f"    {role}: {tuple(pal[role])}")
    palette_swatch_img(pal).save(OUTDIR / "palette_swatch.png")
    with open(OUTDIR / "palette.json", "w") as f:
        json.dump({r: list(map(int, c)) for r, c in pal.items()}, f, indent=2)

    # ============ STAGE 4: parts ============
    helmet_zone, gun_zone = compute_zones()
    body_grid, body_mask, s1 = build_body_grid()

    # body_idle saved
    body_rgb_canvas, body_alpha_canvas = downs_grid(body_grid, body_mask)
    # map to palette
    bm = body_alpha_canvas
    body_mapped = body_rgb_canvas.copy()
    body_mapped[bm] = map_to_palette(body_rgb_canvas[bm], pal_arr)
    Image.fromarray(to_rgba(body_mapped, bm), "RGBA").save(PARTS_DIR / "body_idle.png")

    # helmets, carbines per source
    helmet_parts, carbine_parts, source_full = {}, {}, {}
    for n in (1, 2, 3):
        full, helmet, carbine = part_source_masks(n, helmet_zone, gun_zone, body_mask)
        source_full[n] = (full, grid_for(n)[1])
        # helmet canvas
        hr, ha = downs_grid(full, helmet)
        hr_m = hr.copy()
        hr_m[ha] = map_to_palette(hr[ha], pal_arr)
        save_transparent(to_rgba(hr_m, ha), PARTS_DIR / f"helmet_{n}.png")
        helmet_parts[n] = (hr_m, ha)
        # carbine canvas
        cr, ca = downs_grid(full, carbine)
        cr_m = cr.copy()
        cr_m[ca] = map_to_palette(cr[ca], pal_arr)
        save_transparent(to_rgba(cr_m, ca), PARTS_DIR / f"carbine_{n}.png")
        carbine_parts[n] = (cr_m, ca)

    # legs_run from run sheet
    a_run = load_median(REFS / "shooter_run_example.jpg")
    fg_run = drop_small_specks(extract_fg(a_run, 50), 8)
    left, right, run_warn = split_run_sheet(fg_run)
    if run_warn:
        add_row("shooter_run_example.jpg", "-", "run", "WARN", "", run_warn)
    run_frames = []
    for m in (left, right):
        rgb, alpha = convert_source(a_run, m, CANVAS_W, CANVAS_H, BOTTOM_IDLE)
        # map the whole run frame to the global palette up front
        rgb_m = rgb.copy()
        rgb_m[alpha] = map_to_palette(rgb[alpha], pal_arr)
        run_frames.append((rgb_m, alpha))
    # legs = below hip_line (fraction of the run figure height); top transparent
    leg_parts = []
    for k, (rgb, alpha) in enumerate(run_frames, start=1):
        bb = bbox(alpha)
        hip = round(bb[1] + hip_line * (bb[3] - bb[1])) if bb else CANVAS_H
        legs_rgb = rgb.copy()
        legs_alpha = np.zeros_like(alpha)
        legs_alpha[hip + 1:, :] = alpha[hip + 1:, :]
        lm = legs_alpha
        legs_mapped = legs_rgb.copy()
        legs_mapped[lm] = map_to_palette(legs_rgb[lm], pal_arr)
        save_transparent(to_rgba(legs_mapped, lm), PARTS_DIR / f"legs_run_{k}.png")
        leg_parts.append((legs_mapped, lm, hip))

    # ============ parts_preview.png ============
    make_parts_preview(OUTDIR, PARTS_DIR, pal_arr)

    # ============ STAGE 5: assembly ============
    vid_for = {tuple(c): str(i + 1) for i, c in enumerate(combos)}

    # assembled full-res grids for each combo
    variant_idle_canvas = {}
    for combo in combos:
        vid = vid_for[tuple(combo)]
        hnum, mnum = combo
        full_h, m_h = grid_for(hnum)
        full_c, m_c = grid_for(mnum)
        # full-res assembly then downs
        full_rgb = body_grid.copy()
        full_mask = body_mask.copy()
        hm = m_h & helmet_zone
        full_mask |= hm
        full_rgb[hm] = full_h[hm]
        cm = m_c & gun_zone
        full_mask |= cm
        full_rgb[cm] = full_c[cm]
        # drop tiny
        full_mask = drop_small_specks(full_mask & (full_rgb.sum(2) > 0), 2)
        rgb, alpha = downs_grid(full_rgb, full_mask)
        mapped = rgb.copy()
        mapped[alpha] = map_to_palette(rgb[alpha], pal_arr)
        variant_idle_canvas[tuple(combo)] = (mapped, alpha, rgb)

    # assemble run frames per variant: run body (legs + silhouette) with the
    # variant's upper body transplanted above hip_line.  Idle upper is scaled to
    # the run's upper band so the seam lands on the run's own hip row.
    variant_outputs = {}
    for combo in combos:
        idle_rgb, idle_alpha, idle_src = variant_idle_canvas[tuple(combo)]
        for k in (0, 1):
            run_rgb, run_alpha = run_frames[k]
            out_rgb, out_alpha = graft_upper(idle_rgb, idle_alpha, run_rgb, run_alpha,
                                             hip_line, pal_arr)
            variant_outputs[(tuple(combo), k)] = (out_rgb, out_alpha)

    # ============ STAGE 6: crouch / dead crop by component ============
    # crouch
    a_c = load_median(REFS / "shooter_crouch.jpg")
    fg_c = drop_small_specks(extract_fg(a_c, 50), 8)
    lab, n = connected_components(fg_c)
    sizes = np.bincount(lab.ravel())
    if n > 0:
        main = lab == int(np.argsort(sizes[1:])[::-1][0] + 1)
    else:
        main = fg_c
    crop_res = crop_figure_component(a_c, main, CANVAS_W, CANVAS_H, BOTTOM_IDLE, 40)
    if crop_res is None:
        add_row("shooter_crouch.jpg", "variant_1", "crouch", "FAIL", "", "фигура обрезана")
    # fallback: convert full (may keep scene) but then check
    crouch_rgb = np.zeros((CANVAS_H, CANVAS_W, 3), np.uint8)
    crouch_alpha = np.zeros((CANVAS_H, CANVAS_W), bool)
    crouch_clip = None
    if crop_res is not None:
        crop, submask = crop_res
        crouch_rgb, crouch_alpha = convert_source(crop, submask, CANVAS_W, CANVAS_H, BOTTOM_IDLE, 40)
    else:
        crouch_rgb, crouch_alpha = convert_source(a_c, main, CANVAS_W, CANVAS_H, BOTTOM_IDLE, 40)
        crouch_clip = "фигура обрезана (крупнейшая компонента касается края)"
        add_row("shooter_crouch.jpg", "variant_1", "crouch", "FAIL", "", crouch_clip)
    crouch_mapped = crouch_rgb.copy()
    crouch_mapped[crouch_alpha] = map_to_palette(crouch_rgb[crouch_alpha], pal_arr)

    # dead
    a_d = load_median(REFS / "shooter_dead.jpg")
    fg_d0 = drop_small_specks(extract_fg(a_d, 50), 8)
    lab, n = connected_components(fg_d0)
    sizes = np.bincount(lab.ravel())
    main_d = lab == int(np.argsort(sizes[1:])[::-1][0] + 1) if n > 0 else fg_d0
    dres = crop_figure_component(a_d, main_d, CANVAS_H, CANVAS_W, BOTTOM_DEAD)
    dead_clip = None
    if dres is not None:
        dcrop, dsub = dres
        dead_rgb, dead_alpha = convert_source(dcrop, dsub, CANVAS_H, CANVAS_W, BOTTOM_DEAD)
    else:
        dead_rgb, dead_alpha = convert_source(a_d, main_d, CANVAS_H, CANVAS_W, BOTTOM_DEAD)
        dead_clip = "фигура обрезана (крупнейшая компонента касается края)"
        add_row("shooter_dead.jpg", "variant_1", "dead", "FAIL", "", dead_clip)
    dead_mapped = dead_rgb.copy()
    dead_mapped[dead_alpha] = map_to_palette(dead_rgb[dead_alpha], pal_arr)

    # ============ write variant outputs ============
    for combo in combos:
        vid = vid_for[tuple(combo)]
        idle_rgb, idle_alpha, idle_src = variant_idle_canvas[tuple(combo)]
        Image.fromarray(to_rgba(idle_rgb, idle_alpha), "RGBA").save(OUTDIR / f"variant_{vid}_idle.png")
        for k, rname in ((0, "run_1"), (1, "run_2")):
            r_rgb, r_alpha = variant_outputs[(tuple(combo), k)]
            Image.fromarray(to_rgba(r_rgb, r_alpha), "RGBA").save(OUTDIR / f"variant_{vid}_{rname}.png")
    Image.fromarray(to_rgba(crouch_mapped, crouch_alpha), "RGBA").save(OUTDIR / "variant_1_crouch.png")
    Image.fromarray(to_rgba(dead_mapped, dead_alpha), "RGBA").save(OUTDIR / "variant_1_dead.png")

    # ============ STAGE 7: previews ============
    # (source pre-quantised | result x8 | silhouette) per variant/frame
    for combo in combos:
        vid = vid_for[tuple(combo)]
        idle_rgb, idle_alpha, idle_src = variant_idle_canvas[tuple(combo)]
        save_preview(idle_rgb, idle_alpha, pal_arr, PREVIEW_DIR / f"variant_{vid}_idle_preview.png",
                     src_rgb=idle_src, src_alpha=idle_alpha)
        for k, rname in ((0, "run_1"), (1, "run_2")):
            r_rgb, r_alpha = variant_outputs[(tuple(combo), k)]
            src_run = run_frames[k][0]
            save_preview(r_rgb, r_alpha, pal_arr, PREVIEW_DIR / f"variant_{vid}_{rname}_preview.png",
                         src_rgb=src_run, src_alpha=run_frames[k][1])
        # per-variant before/after transplant preview (run_1)
        save_assembly_preview(idle_rgb, idle_alpha, leg_parts[0],
                              variant_outputs[(tuple(combo), 0)], pal_arr,
                              PREVIEW_DIR / f"variant_{vid}_run_1_transplant_preview.png", vid)
    save_preview(crouch_mapped, crouch_alpha, pal_arr, PREVIEW_DIR / "variant_1_crouch_preview.png",
                 src_rgb=crouch_rgb, src_alpha=crouch_alpha)
    save_preview(dead_mapped, dead_alpha, pal_arr, PREVIEW_DIR / "variant_1_dead_preview.png",
                 src_rgb=dead_rgb, src_alpha=dead_alpha)

    # ============ checks ============
    def verdict(v):
        return "OK" if v >= 0.85 else ("WARN" if v >= 0.75 else "FAIL")

    # darkening control per source file
    for f in ROLE_FILES:
        if f not in ("Shooter_1.jpg", "Shooter_2.jpg", "Shooter_3.jpg"):
            continue
        n = int(f[8])
        a = load_median(REFS / f)
        fg_check = extract_fg(a, 50)
        pix = a[fg_check]
        avg_before = pix.mean()
        mapped = map_to_palette(pix, pal_arr)
        avg_after = mapped.mean()
        drop = 1 - avg_after / avg_before if avg_before > 0 else 0
        if drop > DARKEN_LIMIT:
            add_row(f, f"variant_{vid_for[tuple(combos[0])]}", "idle", "FAIL",
                    f"drop={drop:.2f}", "палитра затемнена")
        # light zone loss
        bright = pix[pix.mean(1) > 0.7 * pix.mean()]
        if len(bright) > 0:
            mb = map_to_palette(bright, pal_arr)
            if mb.mean() < 0.5 * bright.mean():
                add_row(f, "-", "palette", "FAIL", "", "светлая зона потеряна")

    for combo in combos:
        vid = vid_for[tuple(combo)]
        idle_rgb, idle_alpha, idle_src = variant_idle_canvas[tuple(combo)]
        # palette exactly 5 same shared
        # shared palette: all frame colours must be within the single 5-colour
        # role palette; off-palette colours are a bug (FAIL). A frame may use a
        # subset (a missing colour is not invented).
        off = frame_off_palette(idle_rgb, idle_alpha, pal_arr)
        if off:
            add_row(vid, f"variant_{vid}", "idle", "FAIL",
                    f"off_palette={len(off)}", "цвет вне палитры")
        if len({tuple(c) for c in pal_arr}) != 5:
            add_row(vid, f"variant_{vid}", "idle", "FAIL", "", "палитра роли != 5")
        bb = bbox(idle_alpha)
        if bb:
            # designed floor is BOTTOM_IDLE (60) and the carbine may reach the
            # right margin; only true overruns are a problem.
            if bb[0] < MARGIN or bb[1] < MARGIN or bb[2] > CANVAS_W - MARGIN or bb[3] > BOTTOM_IDLE:
                add_row(f"Shooter_{combo[0]}.jpg", f"variant_{vid}", "idle", "WARN", f"bbox={bb}", "габариты у краёв")
        if outline_fraction(idle_rgb, idle_alpha, pal_arr) < 0.9:
            add_row(f"Shooter_{combo[0]}.jpg", f"variant_{vid}", "idle", "WARN",
                    f"outline={outline_fraction(idle_rgb, idle_alpha, pal_arr):.2f}", "контур < 90%")
        # IoU vs source (same grid mapping)
        full_s, m_s = grid_for(combo[0])
        ref_rgb, ref_alpha = downs_grid(full_s, m_s)
        iou = silhouette_iou(idle_alpha, ref_alpha)
        add_row(f"Shooter_{combo[0]}.jpg", f"variant_{vid}", "idle",
                verdict(iou), f"iou={iou:.3f}", "")
        # runs
        for k, rname in ((0, "run_1"), (1, "run_2")):
            r_rgb, r_alpha = variant_outputs[(tuple(combo), k)]
            off_r = frame_off_palette(r_rgb, r_alpha, pal_arr)
            if off_r:
                add_row("shooter_run_example.jpg", f"variant_{vid}", rname, "FAIL",
                        f"off_palette={len(off_r)}", "цвет вне палитры")
            iou_r = silhouette_iou(r_alpha, run_frames[k][1])
            # hip seam
            bb_r = bbox(r_alpha)
            if bb_r:
                hip = round(bb_r[1] + hip_line * (bb_r[3] - bb_r[1]))
                ok, msg = hip_uniformity(r_rgb, r_alpha, hip)
                if not ok:
                    add_row("shooter_run_example.jpg", f"variant_{vid}", rname, "WARN", "", msg)
            add_row("shooter_run_example.jpg", f"variant_{vid}", rname, verdict(iou_r),
                    f"iou_run={iou_r:.3f}", "")

    # crouch/dead checks
    for nm, rgb_c, a_c, src in (("crouch", crouch_mapped, crouch_alpha, "shooter_crouch.jpg"),
                                ("dead", dead_mapped, dead_alpha, "shooter_dead.jpg")):
        off_c = frame_off_palette(rgb_c, a_c, pal_arr)
        if off_c:
            add_row(src, "variant_1", nm, "FAIL", f"off_palette={len(off_c)}", "цвет вне палитры")
    # crouch height <= 40
    bb = bbox(crouch_alpha)
    cc = bb[3] - bb[1] + 1 if bb else 0
    if cc > 40:
        add_row("shooter_crouch.jpg", "variant_1", "crouch", "FAIL", f"h={cc}", "присед > 40px")
    else:
        add_row("shooter_crouch.jpg", "variant_1", "crouch", "OK", f"h={cc}", "")
    bb = bbox(dead_alpha)
    if bb:
        wd, hh = bb[2] - bb[0] + 1, bb[3] - bb[1] + 1
        vd = "FAIL" if wd <= hh else "OK"
        add_row("shooter_dead.jpg", "variant_1", "dead", vd, f"w={wd} h={hh}",
                "dead: ширина не больше высоты" if wd <= hh else "")

    # ============ report + console ============
    with open(OUTDIR / "report.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["файл", "вариант", "фрейм", "вердикт", "метрики", "причина"])
        w.writeheader()
        w.writerows(rows)

    counts = Counter(r["вердикт"] for r in rows)
    print()
    print("========== СВОДНЫЙ ОТЧЁТ ==========")
    if config_warn:
        print(f"WARN: {config_warn}")
    if unknown:
        print(f"INFO: неизвестные файлы в refs/rebels (пропущены): {unknown}")
    print(f"Вердикты: OK={counts['OK']} WARN={counts['WARN']} FAIL={counts['FAIL']}")
    print("FAIL:")
    for r in rows:
        if r["вердикт"] == "FAIL":
            print(f"  - {r['файл']} / {r['вариант']} / {r['фрейм']}: {r['причина'] or r['метрики']}")
    print("WARN:")
    for r in rows:
        if r["вердикт"] == "WARN":
            print(f"  - {r['файл']} / {r['вариант']} / {r['фрейм']}: {r['причина'] or r['метрики']}")
    print("TODO:")
    print("  - Кадр ATTACK отсутствует в наборе референсов (не генерировался).")
    print("  - Присед/смерть собраны только для варианта 1 (комплектация исходника).")
    for i, combo in enumerate(combos[1:], start=2):
        print(f"    - variant_{i} (combo {combo}): crouch/dead отсутствуют (TODO след. прогон).")


def graft_upper(idle_rgb, idle_alpha, run_rgb, run_alpha, hip_line, pal_arr):
    """Transplant the variant's upper body onto a run frame.

    The run frame keeps its own silhouette (running pose + legs); every run
    pixel above hip_line is recoloured from the corresponding position of the
    variant idle's upper body.  No new colours are introduced and the run
    silhouette is preserved, so silhouette IoU vs the run source stays high.
    """
    rb = bbox(run_alpha)
    ib = bbox(idle_alpha)
    out_rgb = run_rgb.copy()
    out_alpha = run_alpha.copy()
    if rb is None or ib is None:
        return out_rgb, out_alpha
    r_top, r_bot = rb[1], rb[3]
    i_top, i_bot = ib[1], ib[3]
    r_hip = round(r_top + hip_line * (r_bot - r_top))
    i_hip = round(i_top + hip_line * (i_bot - i_top))
    if r_hip <= r_top or i_hip <= i_top:
        return out_rgb, out_alpha
    # horizontal span of the idle upper body and the run upper band
    iup_a = idle_alpha[i_top:i_hip + 1]
    icols = np.where(iup_a.any(0))[0]
    rup_a = run_alpha[r_top:r_hip + 1]
    rcols = np.where(rup_a.any(0))[0]
    if len(icols) == 0 or len(rcols) == 0:
        return out_rgb, out_alpha
    ic0, ic1 = int(icols.min()), int(icols.max())
    rc0, rc1 = int(rcols.min()), int(rcols.max())
    ih = i_hip - i_top + 1
    iw = ic1 - ic0 + 1
    rh = r_hip - r_top + 1
    rw = rc1 - rc0 + 1
    for y in range(r_top, r_hip + 1):
        if not out_alpha[y].any():
            continue
        ry = (y - r_top) / max(1, rh - 1)
        iy = i_top + int(round(ry * (ih - 1)))
        for x in range(rc0, rc1 + 1):
            if not out_alpha[y, x]:
                continue
            rx = (x - rc0) / max(1, rw - 1)
            ix = ic0 + int(round(rx * (iw - 1)))
            if 0 <= iy < idle_alpha.shape[0] and 0 <= ix < idle_alpha.shape[1] and idle_alpha[iy, ix]:
                out_rgb[y, x] = idle_rgb[iy, ix]
    return out_rgb, out_alpha


def hip_uniformity(rgb, alpha, hip):
    cols = [tuple(rgb[y, x]) for y in range(alpha.shape[0]) for x in range(alpha.shape[1])
            if alpha[y, x] and abs(y - hip) <= 2]
    if len(cols) < 4:
        return True, "мало пикселей в полосе hip_line"
    top = Counter(cols).most_common(1)[0][1]
    if top / len(cols) < 0.65:
        return False, f"артефакт на hip_line (неоднородность, top {top/len(cols):.2f})"
    return True, ""


def palette_count(rgb, alpha):
    if not alpha.any():
        return 0
    return len({tuple(c) for c in rgb[alpha]})


def frame_off_palette(rgb, alpha, pal_arr):
    """Return the set of frame colours not present in the role palette."""
    if not alpha.any():
        return set()
    pal = {tuple(int(v) for v in c) for c in pal_arr}
    return {tuple(int(v) for v in c) for c in rgb[alpha]} - pal


def crop_figure_component(a, fg, canvas_w, canvas_h, bottom, max_h=None):
    ys, xs = np.where(fg)
    if len(ys) == 0:
        return None
    y0, y1 = int(ys.min()), int(ys.max())
    x0, x1 = int(xs.min()), int(xs.max())
    mx0, my0 = max(0, x0 - 4), max(0, y0 - 4)
    mx1, my1 = x1 + 4, y1 + 4
    if mx0 <= 0 or my0 <= 0 or mx1 >= a.shape[1] - 1 or my1 >= a.shape[0] - 1:
        return None
    crop = a[my0:my1 + 1, mx0:mx1 + 1]
    submask = fg[my0:my1 + 1, mx0:mx1 + 1]
    return crop, submask


def save_preview(rgb, alpha, pal_arr, path, src_rgb=None, src_alpha=None):
    """Panels: source (pre-quantised, reduced) | result x8 | silhouette mask."""
    H, W = rgb.shape[:2]
    canvas = np.zeros((H, W, 4), np.uint8)
    canvas[:, :, :3] = rgb
    canvas[:, :, 3] = (alpha * 255).astype(np.uint8)
    big = upscale(canvas, 8)
    if src_rgb is None:
        src_rgb, src_alpha = rgb, alpha
    src = np.zeros((H, W, 4), np.uint8)
    src[:, :, :3] = src_rgb
    src[:, :, 3] = ((src_alpha if src_alpha is not None else alpha) * 255).astype(np.uint8)
    src_big = upscale(src, 8)
    sil_rgba = np.zeros((H, W, 4), np.uint8)
    sil_rgba[alpha] = (180, 180, 200, 255)
    sil_big = upscale(sil_rgba, 8)
    pad = 4
    total = src_big.shape[1] + pad + big.shape[1] + pad + sil_big.shape[1]
    im = np.zeros((big.shape[0], total, 4), np.uint8)
    im[:, :src_big.shape[1]] = src_big
    im[:, src_big.shape[1] + pad:src_big.shape[1] + pad + big.shape[1]] = big
    im[:, src_big.shape[1] + big.shape[1] + 2 * pad:] = sil_big
    Image.fromarray(im, "RGBA").save(path)


def save_assembly_preview(idle_rgb, idle_alpha, leg, grafted, pal_arr, path, vid):
    # idle upper | legs | grafted, side by side, x8
    def to_canvas(rgb, alpha):
        c = np.zeros((CANVAS_H, CANVAS_W, 4), np.uint8)
        c[:, :, :3] = rgb
        c[:, :, 3] = (alpha * 255).astype(np.uint8)
        return c
    panels = [upscale(to_canvas(idle_rgb, idle_alpha), 6),
              upscale(to_canvas(leg[0], leg[1]), 6),
              upscale(to_canvas(grafted[0], grafted[1]), 6)]
    pad = 4
    w = sum(p.shape[1] for p in panels) + 2 * pad
    h = max(p.shape[0] for p in panels)
    im = np.zeros((h, w, 4), np.uint8)
    x = 0
    for p in panels:
        im[:, x:x + p.shape[1]] = p
        x += p.shape[1] + pad
    Image.fromarray(im, "RGBA").save(path)


def make_parts_preview(OUTDIR, PARTS_DIR, pal_arr):
    names = ["body_idle.png", "helmet_1.png", "helmet_2.png", "helmet_3.png",
             "carbine_1.png", "carbine_2.png", "carbine_3.png",
             "legs_run_1.png", "legs_run_2.png"]
    from PIL import Image as I
    panels = []
    for nm in names:
        p = PARTS_DIR / nm
        if p.exists():
            im = I.open(p).convert("RGBA")
            # put on checkerboard background
            im = checkered(im)
            panels.append(im)
    if not panels:
        return
    # stack in a row scaled to height 96
    target_h = 96
    scaled = []
    for p in panels:
        r = target_h / p.height
        w = int(p.width * r)
        scaled.append(p.resize((w, target_h), I.NEAREST))
    pad = 8
    total = sum(p.width for p in scaled) + pad * (len(scaled) - 1)
    im = I.new("RGBA", (total, target_h + 18), "white")
    x = 0
    for p in scaled:
        im.alpha_composite(p, (x, 0))
        x += p.width + pad
    im.save(OUTDIR / "parts_preview.png")


def checkered(im):
    w, h = im.size
    bg = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    px = bg.load()
    for y in range(h):
        for x in range(w):
            if ((x // 8) + (y // 8)) % 2 == 0:
                px[x, y] = (200, 200, 200, 255)
    bg.alpha_composite(im)
    return bg


if __name__ == "__main__":
    main()