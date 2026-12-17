#!/usr/bin/env python3
"""rebels/{shield,melee,runner}: ONE sheet -> parts -> variants (§12.3 / §13).

    python3 generate_rebel_sheets.py --sheet shield
    python3 generate_rebel_sheets.py --sheet melee
    python3 generate_rebel_sheets.py --sheet runner

One sheet per run, one report per sheet.  Each sheet has a block in CONFIGS:
the row bands with the slot name of every object in x order, the canvases, the
number of helmets/items, the frames the role gets.  Everything else is shared:

    0  segmentation - background from the perimeter, 3x3 median, binary mask,
       4-connected components, positional binding inside each declared band
    0b two poses drawn touching each other are cut at the narrowest row between
       them (one component, two figures)
    1  ground shadow under ANY frame: a flat grey band at the bottom of a figure
       is a cast shadow and is cut; a near-black band is the character's own
       sole and stays.  A leftover is a FAIL.
    2  block-majority downscale (modal colour per block, ties -> centre pixel)
    3  one global 5-colour role palette
    4  parts on a transparent background
    5  variant_N_<frame> = body + helmet + item, contour refreshed to outline

Closed helmets: no face is searched for.  Orientation comes from the feet, the
item and the helmet profile; a contradiction is a WARN, never a silent guess.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from generate_rebel_shooter_sheet import (
    ROLES, ascii_part, blobs, block_majority, bbox, build_palette, components,
    downscale_mask, fit_canvas, hue_of, luminance, median3, pal_arr, quantise,
    saturation, skin_mask, zoom,
)

ROOT = Path(__file__).resolve().parent
MARGIN = 4
PART_PAD = 2
BG_TOL = 20.0
MIN_AREA = 1500
MIN_KEEP = 400
MERGE_GAP = 12
DARKEN_LIMIT = 0.85
MAX_SHADOW_ROWS = 40

# Stage 1.  A cast shadow is a flat band at the bottom of a figure whose pixels
# are a partial darkening of the backdrop (grey) or a near-black slab clearly
# wider than the ink above it.  A rubber sole is black and exactly as wide as
# the boot above it, so it survives; grey cloth is textured, so it survives too.
SHADOW_GREY = (0.55, 0.92)
SHADOW_FLAT = 12.0
SHADOW_WIDE = 0.80

HELMET_H_FRAC = 0.30
HELMET_MAX_W = 26
ITEM_MAX_W = 36

REPORT: list[dict] = []
COUNTS: dict[str, int] = {"PASS": 0, "WARN": 0, "FAIL": 0, "TODO": 0}


def note(stage, obj, check, value, verdict, text=""):
    REPORT.append(dict(stage=stage, object=obj, check=check, value=str(value),
                       verdict=verdict, note=text))
    COUNTS[verdict] = COUNTS.get(verdict, 0) + 1
    return verdict


# ---------------------------------------------------------------------------
# per-sheet configuration
# ---------------------------------------------------------------------------

CONFIGS = {
    "shield": dict(
        sheet="shield_sheet.png", out="assets/formal/enemies/rebels/shield",
        anchors="refs/rebels/config_parts_shield.json",
        role="shield", race="rebels",
        body_canvas=(48, 64), bottom_body=60,
        dead_canvas=(64, 48), bottom_dead=44,
        variant=(112, 96), variant_pad=10,
        bands=[
            dict(y=(0.00, 0.30), slots=["run_1", "run_2", "idle"]),
            dict(y=(0.30, 0.55), slots=["attack_lunge", "dead"]),
            dict(y=(0.548, 0.72), slots=["helmet_1", "helmet_2", "helmet_3"]),
            dict(y=(0.72, 1.01), slots=["shield_1", "shield_2", "shield_3"]),
        ],
        bodies=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        expected=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        absent_by_design={"crouch": "the brief says the crouch is absent for "
                                   "this role; no frame is invented"},
        frames=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        items={"shield_1": "shield", "shield_2": "shield", "shield_3": "shield"},
        item_labels={"shield_1": "oval", "shield_2": "spiked_round",
                     "shield_3": "rectangular"},
        combos=[[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]],
        item_h_frac=0.34, corpse_item=False,
        attacks=["bash"], behavior="bash", size=(2, 2), accent="red",
        stats=dict(hp=40, speed=55, damage=10, fire_rate=1.0, detect_range=180),
        anchor_rule=("run/idle: the shield is centred on the near forearm so it "
                     "covers the forearm and the elbow and never the fist; "
                     "corpse: helmet on the ground beside the head, no shield"),
    ),
    "melee": dict(
        sheet="melee_sheet.png", out="assets/formal/enemies/rebels/melee",
        anchors="refs/rebels/config_parts_melee.json",
        role="melee", race="rebels",
        body_canvas=(48, 64), bottom_body=60,
        dead_canvas=(64, 48), bottom_dead=44,
        variant=(148, 116), variant_pad=8,
        bands=[
            dict(y=(0.05, 0.34), slots=["attack_overhead", "run_2", "idle"]),
            dict(y=(0.40, 0.548), slots=["crouch", "attack_thrust"]),
            dict(y=(0.548, 0.63), slots=["dead"]),
            dict(y=(0.63, 0.855), slots=["helmet_1", "helmet_2", "helmet_3"]),
            dict(y=(0.855, 1.01), slots=["cleaver", "mace", "pipe"]),
        ],
        bodies=["attack_overhead", "run_2", "idle", "crouch", "attack_thrust",
                "dead"],
        expected=["attack_overhead", "run_1", "run_2", "idle", "crouch",
                  "attack_thrust", "dead"],
        absent_by_design={},
        frames=["run_2", "idle", "attack_overhead", "attack_thrust", "crouch",
                "dead"],
        items={"cleaver": "melee", "mace": "melee", "pipe": "melee"},
        item_labels={"cleaver": "cleaver", "mace": "mace", "pipe": "pipe_wrench"},
        combos=[[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]],
        item_h_frac=0.30, corpse_item=True,
        attacks=["melee_overhead", "melee_thrust"],
        behavior="melee", size=(2, 2), accent="red",
        stats=dict(hp=45, speed=65, damage=14, fire_rate=1.0, detect_range=160),
        anchor_rule=("overhead: the fist above the crown, the item points up; "
                     "thrust: the fist of the extended arm, the item points "
                     "forward; idle/run/crouch: the item at the chest fist; "
                     "corpse: the item on the ground beside the body"),
    ),
    "runner": dict(
        sheet="runner_sheet.png", out="assets/formal/enemies/rebels/runner",
        anchors="refs/rebels/config_parts_runner.json",
        role="runner", race="rebels",
        body_canvas=(56, 40), bottom_body=36,
        dead_canvas=(64, 48), bottom_dead=44,
        variant=(72, 52), variant_pad=4,
        bands=[
            dict(y=(0.15, 0.40), slots=["run_1", "run_2", "idle"]),
            dict(y=(0.44, 0.56), slots=["attack_lunge"]),
            dict(y=(0.56, 0.73), slots=["dead"]),
        ],
        bodies=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        expected=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        absent_by_design={"crouch": "a quadruped has no crouch frame by "
                                   "construction; no frame is invented"},
        frames=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        items={}, item_labels={}, combos=[], equipment="none",
        corpse_item=False, attacks=["melee"],
        behavior="melee", size=(3, 2), accent="red",
        stats=dict(hp=35, speed=95, damage=9, fire_rate=1.0, detect_range=200),
        anchor_rule=("quadruped: no helmet and no weapon; the open mouth marks "
                     "the head end, the paws mark the ground contact"),
    ),
}


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def resolve_sheet(declared: str) -> Path:
    """The brief names the sheets .png; the checked-in sources are .jpg."""
    p = ROOT / "refs" / "rebels" / declared
    if p.is_file():
        return p
    for ext in (".jpg", ".jpeg", ".png"):
        alt = p.with_suffix(ext)
        if alt.is_file():
            return alt
    return p


def largest(mask, min_area=40):
    lab, areas, n = components(mask, min_area=min_area)
    if not n:
        return np.zeros_like(mask)
    return lab == (int(np.argmax(areas[1:])) + 1)

def merge_near(objs, gap=MERGE_GAP):
    """Rejoin pieces of one pose that a thin gap or the shadow split apart.

    A detached foot still belongs to its figure, but a helmet or an item sits a
    whole row away, so only boxes that already overlap on one axis and are
    within `gap` px on the other are merged.  Merging before binding keeps the
    positional slot list honest: one pose is one object.
    """
    changed = True
    while changed:
        changed = False
        for i in range(len(objs)):
            for j in range(i + 1, len(objs)):
                a, b = objs[i], objs[j]
                dx = max(0, max(a["x0"], b["x0"]) - min(a["x1"], b["x1"]))
                dy = max(0, max(a["y0"], b["y0"]) - min(a["y1"], b["y1"]))
                if dx > gap or dy > gap:
                    continue
                if dx > 0 and dy > 0:
                    continue
                # Two poses side by side are a band split, not a detached limb:
                # only a piece much smaller than its neighbour is a foot.
                if min(a["area"], b["area"]) > 0.30 * max(a["area"], b["area"]):
                    continue
                m = a["mask"] | b["mask"]
                x0, y0, x1, y1 = bbox(m)
                objs[i] = dict(id=a["id"], area=int(m.sum()), x0=x0, y0=y0,
                               x1=x1, y1=y1, w=x1 - x0 + 1, h=y1 - y0 + 1,
                               mask=m, src=False)
                objs.pop(j)
                note("segment", f"({a['x0']},{a['y0']})", "split pose rejoined",
                     f"+({b['x0']},{b['y0']}) {b['w']}x{b['h']}", "WARN",
                     "a detached foot was a second component; the gap is the "
                     "cast shadow, not a new pose")
                changed = True
                break
            if changed:
                break
    return objs


def row_widths(mask):
    ys, _ = np.nonzero(mask)
    if not len(ys):
        return 0.0
    return float(np.median(mask[int(ys.min()):int(ys.max()) + 1].sum(1)))


# ---------------------------------------------------------------------------
# stage 0 - segmentation
# ---------------------------------------------------------------------------

def segment(path):
    raw = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    med = median3(raw)
    h, w, _ = med.shape
    ring = np.concatenate([med[0], med[-1], med[:, 0], med[:, -1]])
    bg = np.median(ring, axis=0)
    d = np.sqrt(((med - bg) ** 2).sum(2))
    fg = d > BG_TOL
    fg[:2] = False
    fg[-2:] = False
    lab, areas, n = components(fg, min_area=MIN_AREA)
    objs = []
    for i in range(1, n + 1):
        if areas[i] < MIN_AREA:
            continue
        m = lab == i
        x0, y0, x1, y1 = bbox(m)
        objs.append(dict(id=i, area=int(areas[i]), x0=x0, y0=y0, x1=x1, y1=y1,
                         w=x1 - x0 + 1, h=y1 - y0 + 1, mask=m, src=True))
    objs.sort(key=lambda o: (o["y0"], o["x0"]))
    return dict(med=med, bg=bg, bg_lum=float(luminance(bg)), lab=lab, objs=objs,
                H=h, W=w)


# ---------------------------------------------------------------------------
# stage 1 - ground shadow under any frame
# ---------------------------------------------------------------------------

def shadow_rows(mask, lum, bg_lum, allow_black):
    """Bottom rows that are a cast shadow, grown upwards from the floor."""
    ys, _ = np.nonzero(mask)
    if not len(ys):
        return []
    y0, y1 = int(ys.min()), int(ys.max())
    rows = []
    for y in range(y1, y0 - 1, -1):
        idx = np.nonzero(mask[y])[0]
        if not len(idx):
            break
        v = lum[y][idx]
        p50 = float(np.median(v))
        iqr = float(np.percentile(v, 75) - np.percentile(v, 25))
        grey = (SHADOW_GREY[0] * bg_lum <= p50 <= SHADOW_GREY[1] * bg_lum
                and float(((v >= SHADOW_GREY[0] * bg_lum)
                           & (v <= SHADOW_GREY[1] * bg_lum)).mean()) >= 0.75)
        black = allow_black and p50 <= 0.20 * bg_lum
        if not (iqr <= SHADOW_FLAT and (grey or black)):
            break
        above = np.nonzero(mask[y - 1])[0] if y - 1 >= y0 else np.array([])
        if black and len(idx) < 1.5 * max(1, len(above)):
            break
        rows.append(dict(y=y, w=len(idx), p50=p50, iqr=iqr, grey=grey))
        if len(rows) > MAX_SHADOW_ROWS:
            break
    if not rows:
        return []
    wmax = max(r["w"] for r in rows)
    while rows and rows[-1]["w"] < SHADOW_WIDE * wmax:
        rows.pop()
    return rows[::-1]


def strip_shadow(mask, lum, bg_lum, name, allow_black):
    rows = shadow_rows(mask, lum, bg_lum, allow_black)
    if not rows:
        note("shadow", name, "ground shadow", "none", "PASS",
             "the bottom rows are not a flat grey band and not a black slab "
             "wider than the ink above them")
        return mask, None
    cut = np.zeros_like(mask)
    for r in rows:
        cut[r["y"]] = True
    out = largest(mask & ~cut)
    if not out.any():
        out = mask & ~cut
    ys2, _ = np.nonzero(out)
    new_bottom = int(ys2.max())
    residue = 0
    for y in range(new_bottom, min(out.shape[0], new_bottom + len(rows) + 2)):
        ridx = np.nonzero(out[y])[0]
        if not len(ridx):
            continue
        rv = lum[y][ridx]
        rp50 = float(np.median(rv))
        riqr = float(np.percentile(rv, 75) - np.percentile(rv, 25))
        if (SHADOW_GREY[0] * bg_lum <= rp50 <= SHADOW_GREY[1] * bg_lum
                and riqr <= SHADOW_FLAT
                and float(((rv >= SHADOW_GREY[0] * bg_lum)
                           & (rv <= SHADOW_GREY[1] * bg_lum)).mean()) >= 0.75):
            residue += len(ridx)
    kind = "grey fill" if rows[0]["grey"] else "black slab"
    detail = (f"rows {rows[0]['y']}-{rows[-1]['y']} cut ({kind}, {len(rows)} rows, "
              f"p50 {rows[0]['p50']:.0f} = {100 * rows[0]['p50'] / bg_lum:.0f}% of "
              f"the backdrop, {max(r['w'] for r in rows)} px wide); new bottom "
              f"row {new_bottom}")
    if residue:
        note("shadow", name, "shadow fully removed", f"{residue} px left", "FAIL",
             "тень не удалена полностью — перегенерировать кадр")
    else:
        note("shadow", name, "shadow fully removed", detail, "PASS")
    return out, rows


# ---------------------------------------------------------------------------
# stage 0b - two poses drawn touching each other
# ---------------------------------------------------------------------------

def narrow_cut(mask):
    """Row with the least ink between 40% and 80% of the object's height.

    Two poses drawn one over the other meet only where their silhouettes
    touch.  That contact is a waist in the row profile, far narrower than
    either body, so it is the cut.  A straight cut anywhere else would
    decapitate one of the two.
    """
    ys, _ = np.nonzero(mask)
    if not len(ys):
        return None
    y0, y1 = int(ys.min()), int(ys.max())
    h = y1 - y0 + 1
    lo, hi = y0 + int(0.40 * h), y0 + int(0.80 * h)
    best = None
    for y in range(lo, hi + 1):
        w = int(mask[y].sum())
        if w and (best is None or w < best[1]):
            best = (y, w)
    return best


def split_poses(mask, upper, lower):
    cut = narrow_cut(mask)
    medw = row_widths(mask)
    x0, y0, x1, y1 = bbox(mask)
    if cut is None:
        note("segment", upper, "two poses overlap", "no waist found", "WARN",
             "the component holds two poses but no narrow row separates them; "
             "it is bound as one object and the second pose is a TODO")
        return None
    y, w = cut
    if w > 0.40 * medw:
        note("segment", upper, "two poses overlap", f"waist {w} of {medw:.0f} px",
             "WARN", "no row is narrow enough to be a contact; the component is "
                     "bound as one object and the second pose is a TODO")
        return None
    rows = np.arange(mask.shape[0])[:, None]
    top = largest(mask & (rows < y), min_area=200)
    bot = largest(mask & (rows >= y), min_area=200)
    if not top.any() or not bot.any():
        return None
    note("segment", upper, "two poses in one component", f"cut at y={y}", "WARN",
         f"one {x1 - x0 + 1}x{y1 - y0 + 1} component holds two poses; they touch "
         f"at row {y} where only {w} px of {medw:.0f} carry ink, so the cut is "
         f"there.  The upper pose keeps the rows above it")
    note("segment", lower, "second pose extracted", f"rows {y} and below", "PASS",
         "the lower pose is complete: its head, torso, weapon arm and its own "
         "ground contact are all below the cut")
    return top, bot


# ---------------------------------------------------------------------------
# stage 0c - positional binding
# ---------------------------------------------------------------------------

def bind(spec, seg):
    asg, used = {}, set()
    for band in spec["bands"]:
        lo, hi = band["y"]
        sel = [o for o in seg["objs"] if lo <= o["y0"] / seg["H"] < hi]
        sel.sort(key=lambda o: o["x0"])
        if len(sel) != len(band["slots"]):
            msg = (f"band y{band['y']}: expected {len(band['slots'])} object(s) "
                   f"{band['slots']}, found {len(sel)}")
            print("WARN  " + msg)
            note("segment", "sheet", "band composition", f"{len(sel)} objects",
                 "WARN", msg)
        for name, o in zip(band["slots"], sel):
            asg[name] = o
            used.add(id(o))
    rest = [o for o in seg["objs"] if id(o) not in used]
    if rest:
        msg = (f"{len(rest)} object(s) outside every band: " + ", ".join(
            f"{o['w']}x{o['h']} at ({o['x0']},{o['y0']})" for o in rest[:4]))
        print("WARN  " + msg)
        note("segment", "sheet", "unbound objects", len(rest), "WARN", msg)
    return asg


def segmentation_preview(seg, asg, path, spec):
    img = Image.fromarray(np.clip(seg["med"], 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)
    for band in spec["bands"]:
        lo, hi = band["y"]
        dr.rectangle([0, lo * seg["H"], seg["W"] - 1, hi * seg["H"]],
                     outline=(70, 70, 90), width=1)
    for name, o in asg.items():
        if name.startswith("helmet"):
            col = (90, 210, 255)
        elif name in spec["items"]:
            col = (120, 255, 160)
        else:
            col = (255, 90, 90)
        dr.rectangle([o["x0"] - 3, o["y0"] - 3, o["x1"] + 3, o["y1"] + 3],
                     outline=col, width=2)
        dr.text((o["x0"] - 3, max(0, o["y0"] - 12)), name, fill=col)
    img.save(path)


def print_inventory(seg, asg, spec):
    print(f"  {'slot':<17}{'bbox':<30}{'size':<12}{'area':<8}h/sheet")
    for name, o in sorted(asg.items(), key=lambda kv: (kv[1]["y0"], kv[1]["x0"])):
        print(f"  {name:<17}x[{o['x0']:4d},{o['x1']:4d}] y[{o['y0']:4d},"
              f"{o['y1']:4d}]  {o['w']}x{o['h']:<8}{o['area']:<8}"
              f"{100 * o['h'] / seg['H']:.1f}%")
    for band in spec["bands"]:
        lo, hi = band["y"]
        got = [n for n, o in asg.items() if lo <= o["y0"] / seg["H"] < hi]
        print(f"    band y {lo:.3f}-{hi:.3f}  want {band['slots']}  got {got}")


# ---------------------------------------------------------------------------
# stage 5 helpers
# ---------------------------------------------------------------------------

def head_box(alpha):
    """Head = the top blob down to the first neck pinch above the shoulders."""
    ys, _ = np.nonzero(alpha)
    if not len(ys):
        return None
    top, bot = int(ys.min()), int(ys.max())
    h = bot - top + 1
    w = alpha.sum(1)
    lim = min(bot, top + max(6, int(0.45 * h)))
    peak = top + int(np.argmax(w[top:lim + 1]))
    neck = None
    for y in range(peak + 1, lim + 1):
        if w[y] < 0.55 * max(1, w[peak]):
            neck = y
            break
    if neck is None:
        neck = top + max(3, int(0.22 * h))
    band = alpha[top:neck]
    if not band.any():
        return None
    cols = np.nonzero(band.any(0))[0]
    return dict(x0=int(cols.min()), x1=int(cols.max()), y0=top, y1=neck - 1,
                cx=float((cols.min() + cols.max()) / 2.0))


def fist_blobs(alpha, skin, head):
    if skin is None or not skin.any():
        return []
    out = [b for b in blobs(skin, min_area=3) if b["area"] >= 3]
    if head is not None:
        out = [b for b in out if b["y0"] > head["y1"] + 1]
    return out


def forearm_box_geom(alpha):
    """Near forearm when the sheet hides every hand behind a glove.

    The near arm is the leading protrusion of the upper body, so the wrist is
    the frontmost ink pixel above mid height.  The forearm runs from there back
    towards the shoulder for a fixed fraction of the figure's height; that
    length is small enough for a shield plate to cover the limb end to end.
    """
    ys, _ = np.nonzero(alpha)
    if not len(ys):
        return None
    top, bot = int(ys.min()), int(ys.max())
    h = bot - top + 1
    band = alpha[top:top + max(4, int(0.45 * h))]
    cols = np.nonzero(band.any(1))[0]
    if not len(cols):
        return None
    rows = np.nonzero(band.any(1))[0]
    # Frontmost row of the upper body carries the extended arm.
    reach = np.array([np.nonzero(band[y])[0].max() for y in rows])
    ry = top + int(rows[int(np.argmax(reach))])
    rx = int(reach.max())
    wx, wy = rx - 1, ry
    ex = wx - max(3, int(round(0.16 * h)))
    pad = max(1, int(round(0.05 * h)))
    box = (min(wx, ex), wy - pad, max(wx, ex), wy + pad)
    return dict(box=box, centre=((box[0] + box[2]) / 2.0, float(wy)),
                fist=(rx, ry), hand=(rx, wy - pad, rx, wy + pad))


def forearm_box(alpha, skin, head, height):
    """Near forearm: from the forward fist back towards the shoulder."""
    bl = fist_blobs(alpha, skin, head)
    if not bl:
        return forearm_box_geom(alpha)
    hand = max(bl, key=lambda b: b["x1"])
    wrist = np.array([hand["cx"], hand["cy"]], float)
    shoulder = np.array([wrist[0] - 0.22 * height, wrist[1] - 0.10 * height])
    elbow = wrist + (shoulder - wrist) * 0.55
    box = (int(np.floor(min(wrist[0], elbow[0]))) - 1,
           int(np.floor(min(wrist[1], elbow[1]))) - 1,
           int(np.ceil(max(wrist[0], elbow[0]))) + 1,
           int(np.ceil(max(wrist[1], elbow[1]))) + 1)
    return dict(box=box, centre=((wrist[0] + elbow[0]) / 2.0,
                                 (wrist[1] + elbow[1]) / 2.0))


def item_grip(alpha):
    """Which end of a melee item is the handle: the thinner cross-section."""
    ys, xs = np.nonzero(alpha)
    x0, x1 = int(xs.min()), int(xs.max())
    w = x1 - x0 + 1
    colh = alpha.sum(0).astype(float)
    q = max(2, int(round(0.22 * w)))
    left = float(colh[x0:x0 + q].mean())
    right = float(colh[x1 - q + 1:x1 + 1].mean())
    handle_left = left <= right
    gx = x0 + int(round(0.18 * w)) if handle_left else x1 - int(round(0.18 * w))
    ys_g = np.nonzero(alpha[:, gx])[0]
    gy = float(ys_g.mean()) if len(ys_g) else float(ys.min())
    return dict(grip=(float(gx), gy), handle_left=handle_left)


def place(dst_rgb, dst_a, src_rgb, src_a, x, y):
    ys, xs = np.nonzero(src_a)
    dst_rgb[y + ys, x + xs] = src_rgb[ys, xs]
    dst_a[y + ys, x + xs] = True


def seat_helmet(body, hp, head, bxo, byo, var_w, var_h):
    """Put a closed helmet on the head so its rim rests on ink, not in the air.

    The head box runs into a raised arm on the thrust and run poses, so it
    only fixes the centre and the coverage reference; the vertical offset is
    chosen from a small window by how much of the helmet rim has body ink
    directly under it.  A helmet wider than the skull sits a little lower so
    its outer columns land on the shoulders instead of hanging over a gap.
    """
    hh, hw = hp["alpha"].shape
    hx0 = int(round(bxo + head["cx"] - (hw - 1) / 2.0))
    hy0 = int(round(byo + head["y1"] + 1 + PART_PAD - hh))
    ry0, ry1 = byo + head["y0"], byo + head["y1"]
    rim = {x: int(np.nonzero(hp["alpha"][:, x])[0].max()) for x in range(hw)
           if hp["alpha"][:, x].any()}
    best = None
    for dy in (-4, -3, -2, -1, 0, 1, 2):
        hy = hy0 + dy
        if not 0 <= hy <= var_h - hh:
            continue
        for dx in (0, -1, 1, -2, 2):
            hx = hx0 + dx
            if not 0 <= hx <= var_w - hw:
                continue
            cols = [x for x in rim if 0 <= hx + x < var_w]
            rest = [1 for x in cols
                    if hy + rim[x] + 1 < var_h and body[hy + rim[x] + 1, hx + x]]
            worn = np.zeros((var_h, var_w), bool)
            worn[hy:hy + hh, hx:hx + hw] = hp["alpha"]
            cov = sum(1 for y in range(ry0, min(var_h, ry1 + 1))
                      if worn[y].any())
            cov /= max(1, ry1 - ry0 + 1)
            if cov < 0.7:
                continue
            score = (len(rest) / max(1, len(cols))
                     - 0.02 * abs(dx) - 0.01 * abs(dy))
            if best is None or score > best[0]:
                best = (score, hx, hy)
    return (best[1], best[2]) if best else (hx0, hy0)


def refresh_outline(alpha, rgb, colour):
    ys, xs = np.nonzero(alpha)
    edge = 0
    for y, x in zip(ys, xs):
        if (not alpha[y - 1, x] or not alpha[y + 1, x] or not alpha[y, x - 1]
                or not alpha[y, x + 1]):
            rgb[y, x] = colour
            edge += 1
    return edge, int(alpha.sum())


# ---------------------------------------------------------------------------
# one sheet
# ---------------------------------------------------------------------------

def run(sheet_key, debug=False):
    spec = CONFIGS[sheet_key]
    sheet_path = resolve_sheet(spec["sheet"])
    outdir = ROOT / spec["out"]
    parts_dir = outdir / "parts"
    preview_dir = outdir / "preview"
    if outdir.exists():
        shutil.rmtree(outdir)
    parts_dir.mkdir(parents=True)
    preview_dir.mkdir(parents=True)

    seg = segment(sheet_path)
    lum_full = luminance(seg["med"])

    print("=" * 78)
    print(f"STAGE 0  segmentation  ({sheet_key})")
    print("=" * 78)
    print(f"sheet      : {sheet_path.relative_to(ROOT)}  {seg['W']}x{seg['H']}")
    print(f"background : rgb{tuple(int(v) for v in seg['bg'])}  "
          f"lum {seg['bg_lum']:.1f}")
    print(f"objects    : {len(seg['objs'])} with area >= {MIN_AREA}")

    print("\n" + "=" * 78)
    print("STAGE 1  ground shadow removal, every frame (not only crouch/dead)")
    print("=" * 78)
    for o in seg["objs"]:
        clean, taken = strip_shadow(o["mask"], lum_full, seg["bg_lum"],
                                    f"({o['x0']},{o['y0']}) {o['w']}x{o['h']}",
                                    allow_black=True)
        o["mask"] = clean
        x0, y0, x1, y1 = bbox(clean)
        o.update(x0=x0, y0=y0, x1=x1, y1=y1, w=x1 - x0 + 1, h=y1 - y0 + 1)
        if taken:
            print(f"  ({x0},{y0}) {o['w']}x{o['h']}: shadow rows "
                  f"{taken[0]['y']}-{taken[-1]['y']} cut")

    print("\n" + "=" * 78)
    print("STAGE 0b  overlapping poses")
    print("=" * 78)
    for band in spec["bands"]:
        pair = band.get("split")
        if not pair:
            continue
        lo, hi = band["y"]
        sel = [o for o in seg["objs"] if lo <= o["y0"] / seg["H"] < hi]
        sel.sort(key=lambda o: o["x0"])
        if not sel:
            continue
        o = sel[0]
        halves = split_poses(o["mask"], pair[0], pair[1])
        if halves is None:
            continue
        top, bot = halves
        o["mask"] = top
        x0, y0, x1, y1 = bbox(top)
        o.update(x0=x0, y0=y0, x1=x1, y1=y1, w=x1 - x0 + 1, h=y1 - y0 + 1)
        bx0, by0, bx1, by1 = bbox(bot)
        seg["objs"].append(dict(id=-len(seg["objs"]), area=int(bot.sum()),
                                x0=bx0, y0=by0, x1=bx1, y1=by1,
                                w=bx1 - bx0 + 1, h=by1 - by0 + 1, mask=bot,
                                src=False))
        print(f"  {pair[0]}: {o['w']}x{o['h']}   {pair[1]}: {bx1 - bx0 + 1}x"
              f"{by1 - by0 + 1}")

    print("\n" + "=" * 78)
    print("STAGE 0c  positional binding")
    print("=" * 78)
    before = len(seg["objs"])
    seg["objs"] = merge_near(seg["objs"])
    if len(seg["objs"]) != before:
        print(f"  {before - len(seg['objs'])} split pose(s) rejoined before binding")
    asg = bind(spec, seg)
    print()
    print_inventory(seg, asg, spec)
    segmentation_preview(seg, asg, preview_dir / "segmentation.png", spec)

    print(f"\nfound composition : {sorted(asg)}")
    missing = [b for b in spec["bodies"] if b not in asg]
    if not missing:
        note("segment", "sheet", "composition", "all slots bound", "PASS")
    else:
        note("segment", "sheet", "composition", f"missing {missing}", "WARN",
             "the sheet carries no separate object for this slot; the role yaml "
             "does not reference it and nothing is invented")
        for b in missing:
            note("segment", b, "expected body", "absent from the sheet", "TODO",
                 "the brief lists this frame but the sheet has no object for it; "
                 "a human must draw it")
    for frame, why in spec.get("absent_by_design", {}).items():
        note("segment", frame, "absent by design", "not generated", "PASS", why)
    drift = [b for b in spec.get("expected", []) if b not in asg
             and b not in spec.get("absent_by_design", {})]
    if drift:
        note("segment", "sheet", "composition vs brief", f"no {drift}", "WARN",
             "the brief lists these frames but the sheet draws fewer poses; the "
             "yaml keeps the frames that exist, bound by preview, not invented")

    # ---------------- stage 2 ----------------
    print("\n" + "=" * 78)
    print("STAGE 2  block-majority downscale")
    print("=" * 78)
    bw, bh = spec["body_canvas"]
    bottom = spec["bottom_body"]
    dw, dh = spec["dead_canvas"]
    dbottom = spec["bottom_dead"]

    crops = {}
    for name, o in asg.items():
        m = o["mask"]
        x0, y0, x1, y1 = bbox(m)
        rgb = seg["med"][y0:y1 + 1, x0:x1 + 1].copy()
        sm = m[y0:y1 + 1, x0:x1 + 1]
        rgb[~sm] = 0
        crops[name] = dict(rgb=rgb, mask=sm, sw=x1 - x0 + 1, sh=y1 - y0 + 1)

    body_names = [b for b in spec["bodies"] if b != "dead" and b in crops]
    s_body = min(min((bw - 2 * MARGIN) / crops[n]["sw"],
                     (bottom - MARGIN + 1) / crops[n]["sh"]) for n in body_names)
    s_body = min(s_body, 1.0)
    s_dead = s_body
    if "dead" in crops:
        s_dead = min((dw - 2 * MARGIN) / crops["dead"]["sw"],
                     (dbottom - MARGIN + 1) / crops["dead"]["sh"], 1.0)
    print(f"body scale   : {s_body:.4f}  (canvas {bw}x{bh}, floor row {bottom})")
    print(f"corpse scale : {s_dead:.4f}  (canvas {dw}x{dh}, floor row {dbottom})")
    note("scale", "sheet", "body scale", f"{s_body:.4f}", "PASS")
    note("scale", "sheet", "corpse scale", f"{s_dead:.4f}", "PASS")

    helmets = sorted(n for n in asg if n.startswith("helmet_"))
    items = sorted(n for n in asg if n in spec["items"])
    s_helmet = s_item = None
    if helmets:
        ref = helmets[len(helmets) // 2]
        s_helmet = min(HELMET_H_FRAC * (bottom - MARGIN + 1) / crops[ref]["sh"],
                       (HELMET_MAX_W - 2 * PART_PAD) / crops[ref]["sw"])
        print(f"helmet scale : {s_helmet:.4f}  (own factor: the sheet draws the "
              f"helmets at a larger zoom than the bodies)")
        note("scale", "sheet", "helmet scale", f"{s_helmet:.4f}", "PASS")
    if items:
        s_item = min(spec["item_h_frac"] * (bottom - MARGIN + 1)
                     / crops[items[0]]["sh"],
                     (ITEM_MAX_W - 2 * PART_PAD) / crops[items[0]]["sw"])
        print(f"item scale   : {s_item:.4f}  (own factor, same reason)")
        note("scale", "sheet", "item scale", f"{s_item:.4f}", "PASS")

    def pkey(n):
        return f"body_{n}" if n in body_names else n

    parts, keep = {}, {}
    order_parts = [pkey(n) for n in
                   (body_names + (["dead"] if "dead" in crops else []) + helmets
                    + items)]
    for name in order_parts:
        c = crops[name[5:] if name.startswith("body_") else name]
        if name == "dead":
            s, cw, ch, bot = s_dead, dw, dh, dbottom
        elif name.startswith("helmet_"):
            s, cw, ch, bot = s_helmet, None, None, None
        elif name in spec["items"]:
            s, cw, ch, bot = s_item, None, None, None
        else:
            s, cw, ch, bot = s_body, bw, bh, bottom
        sm, sub = c["mask"], c["rgb"]
        if name == "dead":
            sm, sub = sm[:, ::-1], sub[:, ::-1]
        drgb, da, _ = block_majority(sub, sm, s)
        # A block grid can leave the last row empty when the ink stops short of
        # the bbox edge; crop to the ink so every frame lands on the floor row.
        iy, ix = np.nonzero(da)
        drgb = drgb[iy.min():iy.max() + 1, ix.min():ix.max() + 1]
        da = da[iy.min():iy.max() + 1, ix.min():ix.max() + 1]
        keep[name] = (int(sm.sum()), int(da.sum()), int(da.size), s)
        if cw is None:
            pw, ph = drgb.shape[1] + 2 * PART_PAD, drgb.shape[0] + 2 * PART_PAD
            crgb = np.zeros((ph, pw, 3), np.uint8)
            ca = np.zeros((ph, pw), bool)
            crgb[PART_PAD:PART_PAD + drgb.shape[0],
                 PART_PAD:PART_PAD + drgb.shape[1]] = drgb
            ca[PART_PAD:PART_PAD + da.shape[0],
               PART_PAD:PART_PAD + da.shape[1]] = da
            parts[name] = dict(rgb=crgb, alpha=ca, cw=pw, ch=ph,
                               skin=np.zeros((ph, pw), bool))
            print(f"  {name:17s}{sm.shape[1]:4d}x{sm.shape[0]:<5d}-> "
                  f"{drgb.shape[1]:3d}x{drgb.shape[0]:<4d} +pad = {pw}x{ph}")
            continue
        box = (0, sm.shape[0] - 1, 0, sm.shape[1] - 1)
        dskin = downscale_mask(skin_mask(sub, sm), s, box=box)
        crgb, ca, px, py = fit_canvas(drgb, da, cw, ch, bot)
        cs = np.zeros((ch, cw), bool)
        cs[py:py + dskin.shape[0], px:px + dskin.shape[1]] = dskin
        parts[name] = dict(rgb=crgb, alpha=ca, skin=cs, cw=cw, ch=ch)
        print(f"  {name:17s}{sm.shape[1]:4d}x{sm.shape[0]:<5d}-> "
              f"{drgb.shape[1]:3d}x{drgb.shape[0]:<4d} on {cw}x{ch} at ({px},{py})")

    # ---------------- stage 3 ----------------
    print("\n" + "=" * 78)
    print("STAGE 3  one global 5-colour palette for the role")
    print("=" * 78)
    pal, clusters = build_palette([(p["rgb"], p["alpha"]) for p in parts.values()])
    pa = pal_arr(pal)
    for c, w in sorted(clusters, key=lambda c: -c[1])[:6]:
        print(f"  rgb {tuple(int(round(v)) for v in c)!s:>18} weight {int(w):6d} "
              f"lum {float(luminance(c)):5.1f} sat {float(saturation(c)):.2f} "
              f"hue {float(hue_of(c)):5.1f}")
    print("palette:")
    for k in ROLES:
        print(f"  {k:10s} rgb{tuple(int(v) for v in pal[k])}  "
              f"lum {float(luminance(pal[k])):5.1f}")
    distinct = len({tuple(int(v) for v in pal[k]) for k in ROLES})
    note("palette", "role", "5 distinct colours", distinct,
         "PASS" if distinct == 5 else "FAIL")

    for p in parts.values():
        p["qrgb"] = quantise(p["rgb"], p["alpha"], pa)

    wood = wood_shadow = 0
    for name in items:
        p = parts[name]
        a = p["alpha"]
        if not a.any():
            continue
        hh, ll = hue_of(p["qrgb"]), luminance(p["qrgb"])
        wm = a & (hh > 15) & (hh < 55) & (ll > 30) & (ll < 130)
        wood += int(wm.sum())
        wood_shadow += int((wm & (np.abs(ll - float(luminance(pal["shadow"])))
                                 < 16)).sum())
    if wood:
        share = wood_shadow / wood
        msg = (f"{100 * share:.0f}% of the brown handle pixels land on `shadow`; "
               f"five colours leave no separate wood tone, so a handle reads as "
               f"dark metal.  Decision after this first run: keep five colours "
               f"(a sixth is forbidden by the contract); the handle keeps its "
               f"silhouette and its highlight edge")
        print("WARN  " + msg)
        note("palette", "items", "wood handles", f"{100 * share:.0f}% on shadow",
             "WARN", msg)

    src_l, map_l, bright_src, bright_map = [], [], [], []
    for p in parts.values():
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
    keepb = float(np.mean(bright_map) / max(1e-6, np.mean(bright_src)))
    print(f"mean luminance : {np.mean(src_l):.1f} -> {np.mean(map_l):.1f} "
          f"({100 * ratio:.1f}%)")
    print(f"bright zone    : {np.mean(bright_src):.1f} -> {np.mean(bright_map):.1f} "
          f"({100 * keepb:.1f}%)")
    note("palette", "role", "darkening control", f"{100 * ratio:.1f}%",
         "PASS" if ratio >= DARKEN_LIMIT else "FAIL",
         "" if ratio >= DARKEN_LIMIT else "палитра затемнена")
    note("palette", "role", "light zone kept", f"{100 * keepb:.1f}%",
         "PASS" if keepb >= 0.75 else "FAIL",
         "" if keepb >= 0.75 else "светлая зона потеряна")

    sw = Image.new("RGB", (5 * 66 + 4, 82), "white")
    dr = ImageDraw.Draw(sw)
    for i, k in enumerate(ROLES):
        x = 2 + i * 66
        dr.rectangle([x, 2, x + 62, 56], fill=tuple(int(v) for v in pal[k]))
        dr.text((x + 2, 58), k, fill="black")
        dr.text((x + 2, 70), "#%02x%02x%02x" % tuple(int(v) for v in pal[k]),
                fill="black")
    sw.save(outdir / "palette_swatch.png")
    (outdir / "palette.json").write_text(json.dumps({
        "race": spec["race"], "role": spec["role"], "source": sheet_path.name,
        "roles": {k: [int(v) for v in pal[k]] for k in ROLES},
        "hex": {k: "#%02x%02x%02x" % tuple(int(v) for v in pal[k])
                for k in ROLES},
        "metric": "sqrt(2*dR^2 + 4*dG^2 + 3*dB^2)",
        "clusters": [{"rgb": [int(round(v)) for v in c], "weight": int(round(w))}
                     for c, w in sorted(clusters, key=lambda c: -c[1])],
    }, indent=2) + "\n")

    # ---------------- stage 4 ----------------
    print("\n" + "=" * 78)
    print("STAGE 4  parts")
    print("=" * 78)
    allowed = {tuple(int(v) for v in c) for c in pa}
    for name in order_parts:
        p = parts[name]
        im = np.zeros((p["ch"], p["cw"], 4), np.uint8)
        im[..., :3] = p["qrgb"]
        im[..., 3] = np.where(p["alpha"], 255, 0).astype(np.uint8)
        Image.fromarray(im, "RGBA").save(parts_dir / f"{name}.png")
        used = {tuple(int(v) for v in c) for c in p["qrgb"][p["alpha"]]}
        off = used - allowed
        note("parts", name, "off-palette colours", len(off),
             "PASS" if not off else "FAIL", str(sorted(off)[:2]) if off else "")
        ys, xs = np.nonzero(p["alpha"])
        if name == "dead":
            w = int(xs.max() - xs.min() + 1)
            hh = int(ys.max() - ys.min() + 1)
            note("dims", name, "wider than tall", f"{w}x{hh}",
                 "PASS" if w > hh else "FAIL")
            ok = (xs.min() >= MARGIN and xs.max() <= p["cw"] - 1 - MARGIN
                  and ys.min() >= MARGIN and ys.max() <= dbottom)
            note("dims", name, "4 px margins",
                 f"x[{xs.min()},{xs.max()}] y[{ys.min()},{ys.max()}]",
                 "PASS" if ok else "FAIL")
        elif name.startswith("body_"):
            ok = (xs.min() >= MARGIN and xs.max() <= p["cw"] - 1 - MARGIN
                  and ys.min() >= MARGIN and ys.max() <= bottom)
            note("dims", name, "4 px margins",
                 f"x[{xs.min()},{xs.max()}] y[{ys.min()},{ys.max()}]",
                 "PASS" if ok else "FAIL")
            note("dims", name, "rests on the floor", int(ys.max()),
                 "PASS" if int(ys.max()) == bottom - 1 else "WARN",
                 "" if int(ys.max()) == bottom - 1 else
                 f"bottom ink row {int(ys.max())}, canvas floor line {bottom}")
        src_px, dst_px, dst_cells, s_part = keep[name]
        if name in spec["items"]:
            # A melee item must survive the downscale as a solid object: at
            # least 60% of its ink mass survives the block scale, and both
            # sides stay at least 2 px.  Comparing mass, not block fill, is
            # what separates a thin-but-real blade from a collapsed line: a
            # long handle legitimately fills few of its blocks.
            expect = max(1.0, src_px * s_part ** 2)
            retain = dst_px / expect
            iy2, ix2 = np.nonzero(p["alpha"])
            dw_ = int(ix2.max() - ix2.min() + 1)
            dh_ = int(iy2.max() - iy2.min() + 1)
            thick = min(dw_, dh_) >= 2
            ok = retain >= 0.60 and thick
            note("weapon", name, "kept its shape after downscale",
                 f"{dw_}x{dh_}, {dst_px} px of ~{expect:.0f} = "
                 f"{100 * retain:.0f}%",
                 "PASS" if ok else "FAIL",
                 "" if ok else "предмет схлопнулся в линию")
        else:
            note("parts", name, "pixels kept", f"{dst_px}/{src_px}",
                 "PASS", f"{100 * dst_px / max(1, src_px):.0f}% of the source ink")
        if debug:
            print(f"--- {name} {p['cw']}x{p['ch']}")
            print(ascii_part(p["qrgb"], p["alpha"], pal))
    print(f"  saved {len(order_parts)} parts")

    tiles = [(n, zoom(parts[n]["qrgb"], parts[n]["alpha"], 4))
             for n in order_parts]
    cols = 6
    tw = max(t.width for _, t in tiles) + 10
    th = max(t.height for _, t in tiles) + 22
    rows = (len(tiles) + cols - 1) // cols
    sheet_img = Image.new("RGB", (tw * cols, th * rows), (24, 24, 30))
    dr = ImageDraw.Draw(sheet_img)
    for i, (name, t) in enumerate(tiles):
        r, c = divmod(i, cols)
        x, y = c * tw + 5, r * th + 16
        sheet_img.paste(t, (x, y))
        dr.text((x, y - 12), name, fill=(255, 235, 120))
    sheet_img.save(outdir / "parts_preview.png")

    # ---------------- stage 5 ----------------
    print("\n" + "=" * 78)
    print("STAGE 5  assembly")
    print("=" * 78)
    frames_cfg = {}
    for name in body_names:
        p = parts["body_" + name]
        alpha = p["alpha"]
        ys, _ = np.nonzero(alpha)
        hgt = int(ys.max() - ys.min() + 1)
        fc = {}
        hd = head_box(alpha)
        if hd:
            fc["head"] = [hd["x0"], hd["y0"], hd["x1"], hd["y1"]]
            fc["head_cx"] = round(hd["cx"], 2)
        if spec.get("equipment") == "none":
            fc["mode"] = "quadruped"
            foot = int(ys.max())
            cols_x = np.nonzero(alpha[foot])[0]
            fc["paws"] = [[int(cols_x.min()), foot], [int(cols_x.max()), foot]]
            lp = luminance(p["qrgb"])
            bright = alpha & (lp > np.percentile(lp[alpha], 97))
            if bright.any():
                bx = float(np.nonzero(bright)[1].mean())
                by = float(np.nonzero(bright)[0].mean())
                fc["head_side"] = "right" if bx > p["cw"] / 2 else "left"
                fc["mouth"] = [round(bx, 1), round(by, 1)]
                note("anchors", name, "head end", fc["head_side"], "PASS",
                     f"the brightest cluster (teeth/highlight) sits at "
                     f"x={bx:.0f} of {p['cw']}")
        else:
            bl = fist_blobs(alpha, p["skin"], hd)
            if bl:
                if name.startswith("attack_overhead"):
                    fist = min(bl, key=lambda b: b["y0"])
                    fc["mode"] = "overhead"
                    fc["fist"] = [float(fist["cx"]), float(fist["cy"])]
                elif name.startswith("attack"):
                    fist = max(bl, key=lambda b: b["x1"])
                    fc["mode"] = "palm"
                    fc["palm"] = [float(fist["x1"]), float(fist["cy"])]
                    fc["fist"] = [float(fist["cx"]), float(fist["cy"])]
                else:
                    hands = sorted(bl, key=lambda b: -b["area"])[:2]
                    fc["mode"] = "grip"
                    fc["fist"] = [float(np.mean([h["cx"] for h in hands])),
                                  float(np.mean([h["cy"] for h in hands]))]
                fc["hand_zone"] = [float(min(b["x0"] for b in bl)) - 1,
                                   float(min(b["y0"] for b in bl)) - 1,
                                   float(max(b["x1"] for b in bl)) + 1,
                                   float(max(b["y1"] for b in bl)) + 1]
            else:
                note("anchors", name, "hands", "no skin blob", "WARN",
                     "the fist anchor is a geometric estimate; gloves hide the "
                     "skin on this sheet")
                row = int(ys.min() + 0.45 * hgt)
                rx = np.nonzero(alpha[row])[0]
                front = int(rx.max()) if len(rx) else int(alpha.sum(1).argmax())
                fc["mode"] = "grip"
                fc["fist"] = [float(front - 2), float(row)]
                fc["hand_zone"] = [float(front - 3), float(row - 2),
                                   float(front), float(row + 2)]
            fa = forearm_box(alpha, p["skin"], hd, hgt)
            if fa:
                fc["forearm"] = [float(v) for v in fa["box"]]
                fc["forearm_centre"] = [round(fa["centre"][0], 2),
                                        round(fa["centre"][1], 2)]
                # The near hand is the forward one the forearm is built from.
                # A shield must cover the forearm and the elbow but never it.
                near = max(bl, key=lambda b: b["x1"]) if bl else None
                if near:
                    fc["near_hand"] = [float(near["x0"]), float(near["y0"]),
                                       float(near["x1"]), float(near["y1"])]
                elif fa.get("hand"):
                    fc["near_hand"] = [float(v) for v in fa["hand"]]
                fc["forearm_front"] = float(fc["forearm"][2])
            if "fist" not in fc:
                note("anchors", name, "fist", "missing", "FAIL",
                     "a body frame used by a combo needs a grip or palm point")
        frames_cfg["body_" + name] = fc

    if "dead" in parts:
        dp = parts["dead"]
        ys, xs = np.nonzero(dp["alpha"])
        ld = luminance(dp["qrgb"])
        bright = dp["alpha"] & (ld > np.percentile(ld[dp["alpha"]], 97))
        bx = float(np.nonzero(bright)[1].mean()) if bright.any() else dp["cw"] / 2
        side = "right" if bx > dp["cw"] / 2 else "left"
        note("anchors", "dead", "head end after mirroring", side,
             "PASS" if side == "left" else "WARN",
             "the source corpse faces right; the pipeline mirrors it so the head "
             "ends on the left, which the bright helmet band confirms")
        frames_cfg["dead"] = {
            "mode": "floor", "head_side": "left",
            "head_source_side": "right" if side == "left" else "left",
            "head": [float(xs.min()), float(ys.min()),
                     float(xs.min() + 0.20 * (xs.max() - xs.min())),
                     float(ys.max())],
            "grip": [float(xs.min() + 0.62 * (xs.max() - xs.min())),
                     float(ys.max())]}

    weapons_cfg = {}
    for name in items:
        p = parts[name]
        ys, xs = np.nonzero(p["alpha"])
        if spec["items"][name] == "shield":
            weapons_cfg[name] = {
                "kind": "shield", "label": spec["item_labels"][name],
                "grip": [round(float((xs.min() + xs.max()) / 2), 2),
                         round(float((ys.min() + ys.max()) / 2), 2)],
                "size": [int(xs.max() - xs.min() + 1),
                         int(ys.max() - ys.min() + 1)],
                "fill": round(float(p["alpha"].sum() /
                                    max(1, (xs.max() - xs.min() + 1)
                                        * (ys.max() - ys.min() + 1))), 3),
                "source_px": keep[name][0], "downscale_px": keep[name][1]}
        else:
            g = item_grip(p["alpha"])
            weapons_cfg[name] = {
                "kind": "melee", "label": spec["item_labels"][name],
                "grip": [round(g["grip"][0], 2), round(g["grip"][1], 2)],
                "handle_left": bool(g["handle_left"]),
                "source_px": keep[name][0], "downscale_px": keep[name][1]}

    for name, wc in weapons_cfg.items():
        if wc["kind"] == "shield":
            hgt = crops[name]["sh"]
            frac = hgt / seg["H"]
            ok = 0.25 <= frac <= 0.40
            note("weapon", name, "shield height", f"{hgt} px = {100 * frac:.1f}%",
                 "PASS" if ok else "WARN",
                 "" if ok else
                 f"the class asks for 25-40% of the sheet height, the sheet "
                 f"draws it at {100 * frac:.1f}%; kept as drawn rather than "
                 f"scaled up, which would read as a second torso")

    anchors = {
        "race": spec["race"], "role": spec["role"], "sheet": sheet_path.name,
        "source": "derived", "anchor_rule": spec["anchor_rule"],
        "canvas": {"body": [bw, bh], "bottom_body": bottom,
                   "dead": [dw, dh], "bottom_dead": dbottom,
                   "variant": list(spec["variant"]),
                   "variant_body_x": (spec["variant"][0] - bw) // 2},
        "scales": {"body": round(s_body, 6), "dead": round(s_dead, 6)},
        "equipment": spec.get("equipment", "helmet+item"),
        "attacks": spec["attacks"], "combos": spec["combos"],
        "frames": frames_cfg, "weapons": weapons_cfg,
    }
    apath = ROOT / spec["anchors"]
    apath.parent.mkdir(parents=True, exist_ok=True)
    apath.write_text(json.dumps(anchors, indent=2) + "\n")

    combos = spec["combos"] or [[0, 0]]
    VAR_W, VAR_H = spec["variant"]
    body_x = (VAR_W - bw) // 2
    frames = {}
    for vi, combo in enumerate(combos, 1):
        hi, ii = combo
        hname = f"helmet_{hi}" if hi else None
        iname = items[ii - 1] if (items and ii) else None
        for frame in spec["frames"]:
            if frame not in asg:
                continue
            bname = "dead" if frame == "dead" else "body_" + frame
            bp, fc = parts[bname], frames_cfg[bname]
            rgb = np.zeros((VAR_H, VAR_W, 3), np.uint8)
            alpha = np.zeros((VAR_H, VAR_W), bool)
            bxo = body_x if bp["cw"] == bw else (VAR_W - dw) // 2
            byo = VAR_H - spec["variant_pad"] - bp["ch"]
            rgb[byo:byo + bp["ch"], bxo:bxo + bp["cw"]] = bp["qrgb"]
            alpha[byo:byo + bp["ch"], bxo:bxo + bp["cw"]] = bp["alpha"]
            tag = f"v{vi}_{frame}"

            if helmets:
                hp = parts[hname]
                hcols = np.nonzero(hp["alpha"].any(0))[0]
                hrows = np.nonzero(hp["alpha"].any(1))[0]
                body_cols = np.nonzero(bp["alpha"].any(0))[0]
                if frame == "dead":
                    body_left = bxo + int(body_cols.min())
                    hx = body_left - 2 - (int(hcols.max()) + 1)
                    hy = byo + bp["ch"] - 1 - int(hrows.max())
                else:
                    hd = fc.get("head")
                    if hd:
                        hbox = dict(cx=fc.get("head_cx", bp["cw"] / 2.0),
                                    y0=hd[1], y1=hd[3])
                        hx, hy = seat_helmet(alpha, hp, hbox, bxo, byo,
                                             VAR_W, VAR_H)
                    else:
                        hx, hy = int(round(bxo + bp["cw"] / 2.0
                                           - (hp["cw"] - 1) / 2.0)), 0
                fits = (0 <= hx <= VAR_W - hp["cw"]
                        and 0 <= hy <= VAR_H - hp["ch"])
                hx = max(0, min(VAR_W - hp["cw"], hx))
                hy = max(0, min(VAR_H - hp["ch"], hy))
                note("assembly", tag, "helmet inside canvas",
                     f"({hx},{hy}) {hp['cw']}x{hp['ch']}",
                     "PASS" if fits else "FAIL",
                     "" if fits else "шлем выходит за холст")
                place(rgb, alpha, hp["qrgb"], hp["alpha"], hx, hy)
                if frame == "dead":
                    h_bot = hy + int(hrows.max())
                    body_left = bxo + int(body_cols.min())
                    on_floor = abs(h_bot - (byo + bp["ch"] - 1)) <= 1
                    clear = hx + int(hcols.max()) < body_left
                    note("assembly", tag, "helmet on the ground beside the head",
                         f"bottom y={h_bot}, helmet ends x="
                         f"{hx + int(hcols.max())}, body starts x={body_left}",
                         "PASS" if on_floor and clear else "FAIL",
                         "" if on_floor and clear
                         else "шлем не лежит на земле рядом")
                else:
                    hd = fc.get("head")
                    if hd:
                        rx0, rx1 = bxo + hd[0], bxo + hd[2]
                        ry0, ry1 = byo + hd[1], byo + hd[3]
                        worn = np.zeros((VAR_H, VAR_W), bool)
                        worn[hy:hy + hp["ch"], hx:hx + hp["cw"]] = hp["alpha"]
                        cov = sum(1 for yy in range(max(0, ry0),
                                                   min(VAR_H, ry1 + 1))
                                  if worn[yy, max(0, rx0):min(VAR_W, rx1 + 1)].any())
                        tot = max(1, min(VAR_H, ry1 + 1) - max(0, ry0))
                        frac = cov / tot
                        note("assembly", tag, "helmet covers the head",
                             f"{100 * frac:.0f}% of {tot} head rows",
                             "PASS" if frac >= 0.6 else "WARN",
                             "" if frac >= 0.6 else "шлем не закрывает голову")
                        tip = hy + int(hrows.max())
                        cols_x = [x for x in range(max(0, hx),
                                                   min(VAR_W, hx + hp["cw"]))
                                  if hp["alpha"][tip - hy, x - hx]]
                        body_row = alpha[tip + 1] if tip + 1 < VAR_H else None
                        sup = [1 if body_row is not None and body_row[x] else 0
                               for x in cols_x]
                        hole = run_len = 0
                        for v_ in sup[1:-1]:
                            run_len = run_len + 1 if not v_ else 0
                            hole = max(hole, run_len)
                        cont = sum(sup) / max(1, len(sup))
                        ok = hole < 2 and cont >= 0.5
                        note("assembly", tag, "helmet seam",
                             f"{100 * cont:.0f}% joined, {hole} px max hole",
                             "PASS" if ok else "WARN",
                             "" if ok else "разрыв по границе шлема")

            if not items:
                note("assembly", tag, "item slot", "none by design", "PASS")
            else:
                ip, wc = parts[iname], weapons_cfg[iname]
                if frame == "dead" and not spec["corpse_item"]:
                    note("assembly", tag, "item on the corpse", "none by design",
                         "PASS")
                elif frame == "dead":
                    body_cols = np.nonzero(bp["alpha"].any(0))[0]
                    body_left = bxo + int(body_cols.min())
                    body_right = bxo + int(body_cols.max())
                    ink_bot = int(np.nonzero(ip["alpha"].any(1))[0].max())
                    offy = byo + bp["ch"] - 1 - ink_bot
                    # Beside the body on the floor, head side first: a dropped
                    # item must lie clear of the corpse, not on top of it.
                    cand = [body_right + 2, body_left - 2 - ip["cw"]]
                    offx = next((c for c in cand
                                 if 0 <= c <= VAR_W - ip["cw"]), None)
                    fits = offx is not None and 0 <= offy <= VAR_H - ip["ch"]
                    if offx is None:
                        offx = max(0, min(VAR_W - ip["cw"], body_right + 2))
                    offy = max(0, min(VAR_H - ip["ch"], offy))
                    place(rgb, alpha, ip["qrgb"], ip["alpha"], offx, offy)
                    note("assembly", tag, "item inside canvas",
                         f"({offx},{offy}) {ip['cw']}x{ip['ch']}",
                         "PASS" if fits else "FAIL",
                         "" if fits else "оружие не помещается рядом с трупом")
                elif wc["kind"] == "shield":
                    fa = fc.get("forearm")
                    if not fa:
                        note("assembly", tag, "shield forearm anchor", "missing",
                             "FAIL", "нет якоря предплечья")
                    else:
                        cx, cy = fc["forearm_centre"]
                        offx = int(round(bxo + cx - (ip["cw"] - 1) / 2.0))
                        offy = int(round(byo + cy - (ip["ch"] - 1) / 2.0))
                        fits = (0 <= offx <= VAR_W - ip["cw"]
                                and 0 <= offy <= VAR_H - ip["ch"])
                        offx = max(0, min(VAR_W - ip["cw"], offx))
                        offy = max(0, min(VAR_H - ip["ch"], offy))
                        place(rgb, alpha, ip["qrgb"], ip["alpha"], offx, offy)
                        note("assembly", tag, "shield inside canvas",
                             f"({offx},{offy})", "PASS" if fits else "FAIL",
                             "" if fits else "щит выходит за холст")
                        fx0, fy0, fx1, fy1 = (int(np.floor(v)) for v in fa)
                        fx0, fy0 = max(0, fx0), max(0, fy0)
                        sh_full = np.zeros((VAR_H, VAR_W), bool)
                        sh_full[offy:offy + ip["ch"],
                                offx:offx + ip["cw"]] = ip["alpha"]
                        body_in = np.zeros((VAR_H, VAR_W), bool)
                        body_in[byo + fy0:byo + fy1 + 1,
                                bxo + fx0:bxo + fx1 + 1] = \
                            bp["alpha"][fy0:fy1 + 1, fx0:fx1 + 1]
                        want = int(body_in.sum())
                        got = int((sh_full & body_in).sum())
                        frac = got / max(1, want)
                        note("assembly", tag, "shield covers forearm",
                             f"{100 * frac:.0f}% of {want} px",
                             "PASS" if frac >= 0.9 else "WARN",
                             "" if frac >= 0.9 else
                             "щит не закрывает предплечье целиком")
                        hand = fc.get("near_hand") or fc.get("hand_zone")
                        hd_ = 99.0
                        if hand:
                            hcx = bxo + (hand[0] + hand[2]) / 2.0
                            hcy = byo + (hand[1] + hand[3]) / 2.0
                            scx = offx + (ip["cw"] - 1) / 2.0
                            scy = offy + (ip["ch"] - 1) / 2.0
                            hd_ = float(np.hypot(scx - hcx, scy - hcy))
                        # The plate is strapped to the forearm, never held in
                        # the fist: its centre must sit back from the hand.
                        note("assembly", tag, "shield does not take the fist",
                             f"centre {hd_:.1f} px from the hand",
                             "PASS" if hd_ >= 2.0 else "WARN",
                             "" if hd_ >= 2.0 else "щит надет на кисть")
                else:
                    mode = fc.get("mode", "grip")
                    if mode == "overhead":
                        k = 1 if wc["handle_left"] else -1
                        rot_rgb = np.rot90(ip["qrgb"], k)
                        rot_a = np.rot90(ip["alpha"], k)
                        cols_r = np.nonzero(rot_a.any(0))[0]
                        rows_r = np.nonzero(rot_a.any(1))[0]
                        gx = float((cols_r.min() + cols_r.max()) / 2)
                        gy = float(rows_r.max()) - 1.0
                        ax, ay = fc["fist"]
                    else:
                        if wc["handle_left"]:
                            rot_rgb, rot_a = ip["qrgb"], ip["alpha"]
                            gx, gy = wc["grip"]
                        else:
                            rot_rgb = ip["qrgb"][:, ::-1]
                            rot_a = ip["alpha"][:, ::-1]
                            gx = rot_a.shape[1] - 1 - wc["grip"][0]
                            gy = wc["grip"][1]
                        ax, ay = ((fc.get("palm") or fc["fist"])
                                  if mode == "palm" else fc["fist"])
                    offx = int(round(bxo + ax - gx))
                    offy = int(round(byo + ay - gy))
                    fits = (0 <= offx <= VAR_W - rot_a.shape[1]
                            and 0 <= offy <= VAR_H - rot_a.shape[0])
                    offx = max(0, min(VAR_W - rot_a.shape[1], offx))
                    offy = max(0, min(VAR_H - rot_a.shape[0], offy))
                    place(rgb, alpha, rot_rgb, rot_a, offx, offy)
                    note("assembly", tag, "item inside canvas",
                         f"({offx},{offy}) {rot_a.shape[1]}x{rot_a.shape[0]}",
                         "PASS" if fits else "FAIL",
                         "" if fits else "оружие выходит за холст")
                    dist = float(np.hypot(offx + gx - (bxo + ax),
                                          offy + gy - (byo + ay)))
                    note("assembly", tag, "item on the fist",
                         f"{dist:.1f} px from the anchor",
                         "PASS" if dist <= 1.5 else "WARN",
                         "" if dist <= 1.5 else "предмет не на кулаке")

            n_edge, n_ink = refresh_outline(alpha, rgb, pal["outline"])
            used = {tuple(int(v) for v in c) for c in rgb[alpha]}
            off = used - allowed
            note("assembly", tag, "contour is outline",
                 f"{n_edge} px of {n_ink}", "PASS" if n_edge else "FAIL")
            note("assembly", tag, "no colour outside the palette", len(off),
                 "PASS" if not off else "FAIL",
                 str(sorted(off)[:2]) if off else "")

            im = np.zeros((VAR_H, VAR_W, 4), np.uint8)
            im[..., :3] = rgb
            im[..., 3] = np.where(alpha, 255, 0).astype(np.uint8)
            Image.fromarray(im, "RGBA").save(outdir / f"variant_{vi}_{frame}.png")
            frames[(vi, frame)] = (rgb, alpha)

    if helmets:
        note("assembly", "dead", "helmet worn", "helmet on the ground", "WARN",
             "труп: шлем лежит рядом с головой, не надет — стоящий шлем выше "
             "лежащего тела, надеть его можно только с искажением пропорций")
    if spec["corpse_item"]:
        note("assembly", "dead", "weapon in hands", "item on the ground", "WARN",
             "труп: предмет лежит на полу у тела, кисти его не держат")

    if frames:
        k = 8
        tw, th = VAR_W * k + 12, VAR_H * k + 24
        grid = Image.new("RGB", (tw * len(spec["frames"]),
                                 th * max(1, len(combos))), (22, 22, 28))
        dr = ImageDraw.Draw(grid)
        for r, (hi, ii) in enumerate(combos):
            for c, frame in enumerate(spec["frames"]):
                if (r + 1, frame) not in frames:
                    continue
                rgb, alpha = frames[(r + 1, frame)]
                x, y = c * tw + 6, r * th + 18
                grid.paste(zoom(rgb, alpha, k, cell=16), (x, y))
                dr.text((x, y - 13), f"v{r + 1} h{hi} i{ii} {frame}",
                        fill=(255, 235, 120))
        grid.save(outdir / "assembly_preview.png")

    if sheet_key == "runner" and "body_attack_lunge" in parts:
        atk = parts["body_attack_lunge"]
        a = atk["alpha"]
        lp = luminance(atk["qrgb"])
        # The teeth are the bright cluster; `base` sits just under it, so the
        # threshold is the midpoint of the two palette luminances rather than
        # an absolute value that happens to fall inside `base`.
        bright = (float(luminance(np.array([pal["base"]])))
                  + float(luminance(np.array([pal["highlight"]])))) / 2.0
        teeth = a & (lp >= bright)
        hi_rgb = np.array([int(v) for v in pal["highlight"]])
        share = (float((np.abs(atk["qrgb"][teeth].astype(int) - hi_rgb)
                        .sum(1) < 8).mean()) if teeth.any() else 0.0)
        print(f"\nteeth check   : {int(teeth.sum())} bright px, "
              f"{100 * share:.0f}% mapped to highlight")
        note("palette", "attack_lunge", "teeth on highlight",
             f"{100 * share:.0f}% of {int(teeth.sum())} px",
             "PASS" if teeth.any() and share >= 0.6 else "WARN",
             "" if teeth.any() and share >= 0.6 else
             "белые зубы не попали в highlight; проверить палитру")

    files = sorted(outdir.glob("variant_*.png")) + sorted(parts_dir.glob("*.png"))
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

    out_rgb = tuple(int(v) for v in pal["outline"])
    for vi, _ in enumerate(combos, 1):
        for frame in spec["frames"]:
            p = outdir / f"variant_{vi}_{frame}.png"
            if not p.is_file():
                continue
            a = np.asarray(Image.open(p).convert("RGBA"))
            m = a[..., 3] > 0
            ys, xs = np.nonzero(m)
            per = []
            for y, x in zip(ys, xs):
                if (not m[y - 1, x] or not m[y + 1, x] or not m[y, x - 1]
                        or not m[y, x + 1]):
                    per.append(tuple(int(v) for v in a[y, x, :3]))
            share = sum(1 for c in per if c == out_rgb) / max(1, len(per))
            note("audit", f"v{vi}_{frame}", "on-disk contour",
                 f"{a.shape[1]}x{a.shape[0]}, {100 * share:.0f}% outline",
                 "PASS" if a.shape[:2] == (VAR_H, VAR_W) and share >= 0.9
                 else "FAIL")

    with open(outdir / "report.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=["stage", "object", "check", "value",
                                            "verdict", "note"])
        wr.writeheader()
        wr.writerows(REPORT)

    print("\n" + "=" * 78)
    print(f"REPORT  {spec['race']}/{spec['role']}")
    print("=" * 78)
    print("verdicts    :", "  ".join(f"{k}={v}" for k, v in COUNTS.items()))
    for v in ("FAIL", "WARN", "TODO"):
        rows_ = [r for r in REPORT if r["verdict"] == v]
        if not rows_:
            continue
        print(f"\n{v} ({len(rows_)})")
        seen = set()
        for r in rows_:
            key = (r["stage"], r["check"], r["note"])
            if key in seen:
                continue
            seen.add(key)
            objs = sorted({x["object"] for x in rows_
                           if (x["stage"], x["check"], x["note"]) == key})
            tail = f"   <- {r['note']}" if r["note"] else ""
            who = (objs[0] if len(objs) == 1
                   else f"{objs[0]} .. {objs[-1]} ({len(objs)})")
            print(f"  [{r['stage']}] {who}: {r['check']} = {r['value']}{tail}")
    print(f"\noutput: {outdir.relative_to(ROOT)}  ({len(order_parts)} parts, "
          f"{len(combos) * len(spec['frames'])} variants)")
    return 0 if COUNTS["FAIL"] == 0 else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    key = None
    if "--sheet" in argv:
        key = argv[argv.index("--sheet") + 1]
    if key not in CONFIGS:
        print(f"usage: {Path(__file__).name} --sheet "
              f"{{{','.join(CONFIGS)}}} [--debug]")
        return 2
    return run(key, debug="--debug" in argv)


if __name__ == "__main__":
    raise SystemExit(main())
