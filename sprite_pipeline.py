#!/usr/bin/env python3
"""Two-phase sprite pipeline (v2).

    python3 sprite_pipeline.py analyze <sheet> <race> <role>   # phase A, stops
    python3 sprite_pipeline.py finalize <race> <role>          # phase B

Phase A (stages 0-6) segments one sheet, removes cast shadows, downscales by
block majority, derives one 5-colour role palette, saves parts under temporary
class names, and writes two *proposals*: parts_proposal.json and
anchors_proposal.json.  It renders the anchor crosses and a test assembly, then
stops.  Nothing an earlier run approved is touched.

The anchor proposal is deliberately slim: it holds only the coordinates a human
reviews or edits.  Per body frame: the head centre and the item anchor.  Per
weapon: the grip and the fore-end (the shot spawn point).  Per helmet: the
anchor point on the helmet that must land on the body's head centre - helmets
differ in shape, so the geometric centre of the helmet image is not always the
attachment point (crest, visor, spikes shift it).  All the derived geometry
(head box, hand zone, forearm, helmet seat) is recomputed from the parts on
read, never stored in the file.

A human edits the proposals and renames them to anchors.json / parts.json.
Phase B (stages 7-10) renames the parts, assembles every frame x every combo
using only anchors.json, writes the GIF previews, validates and reports.  Phase
B never recomputes an anchor.

    refs/<race>/<role>/run.yaml            run configuration, filled before A
    assets/formal/enemies/<race>/<role>/
        anchors_proposal.json              editable proposal (phase A)
        anchors_proposal.orig.json         baseline for anchors_log.json
        parts_proposal.json                editable proposal (phase A)
        anchors.json  parts.json           approved (human)
        anchors_log.json                   proposal -> approved diff
        phase_a/                           segmentation preview
        parts/  palette.json  variant_*.png  *.gif  report.csv   (phase B)

Everything is deterministic: no RNG, no timestamps in artifacts, block-majority
downscale, palette colours only, binary alpha, no anti-aliasing.

Silhouette solidity: a body, corpse or helmet must never contain a transparent
island fully enclosed by ink.  Block-majority downscale can drop a 1-3 px
interior pixel, so it is repainted with the boundary colour (still on the
palette) at the downscale stage.  Finally, finalize re-checks the approved
parts: a hole in a body/corpse/helmet FAILs (a hand edit punched through the
shape), while an item with an opening keeps a WARN because openings there are
intentional.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw

from generate_rebel_shooter_sheet import (
    ROLES, agglomerate, block_majority, bbox, checker, components,
    downscale_mask, fit_canvas, hue_of, kmeans2, luminance, median3, pal_arr,
    pdist, pdists, quantise, saturation, skin_mask, weapon_grip, zoom,
)
from generate_rebel_sheets import (
    fist_blobs, forearm_box, forearm_box_geom, head_box, item_grip, place,
    refresh_outline,
)

ROOT = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

BG_TOL = 20.0
MIN_AREA = 1500
MARGIN = 4
PART_PAD = 2
MERGE_DIST = 30.0
DARKEN_LIMIT = 0.85
LIGHT_LIMIT = 0.75
MAX_SHADOW_ROWS = 40
SHADOW_GREY = (0.55, 0.92)
SHADOW_FLAT = 12.0
SHADOW_WIDE = 0.80
CROP_SLACK = 3
CROSS_RGB = (255, 0, 255)
GLOW_MIN_LUM = 90.0
REPORT_FIELDS = ("stage", "object", "check", "value", "verdict", "note")
ITEM_ROLES = ("weapon_melee", "weapon_ranged", "shield", "helmet")


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def note(rep, stage, obj, check, value, verdict, text=""):
    rep.append(dict(stage=stage, object=str(obj), check=check, value=str(value),
                    verdict=verdict, note=text))
    return verdict


def counts(rep):
    out = {"PASS": 0, "WARN": 0, "FAIL": 0, "TODO": 0}
    for r in rep:
        out[r["verdict"]] = out.get(r["verdict"], 0) + 1
    return out


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def read_json(path):
    return json.loads(path.read_text())


def safe_name(name):
    return bool(name) and all(c.isalnum() or c in "_-" for c in name)


def largest(mask, min_area=40):
    lab, areas, n = components(mask, min_area=min_area)
    if not n:
        return np.zeros_like(mask)
    return lab == (int(np.argmax(areas[1:])) + 1)


def ink_box(alpha):
    ys, xs = np.nonzero(alpha)
    if not len(ys):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def closed_holes(alpha):
    """Transparent 4-components fully enclosed by ink (not touching a border)."""
    bg = ~alpha
    if not bg.any():
        return []
    lab, _, n = components(bg)
    border = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    return [lab == i for i in range(1, n + 1) if i not in border]


def fill_holes(alpha, rgb):
    """Repaint enclosed transparent islands with the modal boundary ink colour.

    Block-majority downscale can drop a pixel that is surrounded by ink,
    leaving a 1-3 px transparent island inside the shape.  Bodies, corpses and
    helmets must come out hole-free, so each island is repainted with the modal
    colour of the ink around it.  The fill colour comes from the part's own
    pixels, so no colour joins the palette.  Returns (alpha, rgb, px).
    """
    holes = closed_holes(alpha)
    if not holes:
        return alpha, rgb, 0
    pad = np.zeros((alpha.shape[0] + 2, alpha.shape[1] + 2, 3), np.uint8)
    pad[1:-1, 1:-1] = rgb
    inkmask = np.zeros((alpha.shape[0] + 2, alpha.shape[1] + 2), bool)
    inkmask[1:-1, 1:-1] = alpha
    out, aout = rgb.copy(), alpha.copy()
    filled = 0
    for h in holes:
        ys, xs = np.nonzero(h)
        nb = []
        for y, x in zip(ys, xs):
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy == 0 and dx == 0:
                        continue
                    if inkmask[y + dy + 1, x + dx + 1]:
                        nb.append(tuple(pad[y + dy + 1, x + dx + 1]))
        if not nb:
            continue
        uq, cnt = np.unique(np.asarray(nb), axis=0, return_counts=True)
        out[h] = uq[int(np.argmax(cnt))]
        aout[h] = True
        filled += int(h.sum())
    return aout, out, filled


def red_hue(h, hues):
    lo, hi = hues
    return h >= lo or h <= hi


def rotate_point(x, y, h, w, k):
    """Exact pixel mapping of np.rot90, so a rotated grip stays on its pixel."""
    m = np.zeros((h, w), bool)
    yi, xi = int(round(y)), int(round(x))
    yi = min(max(yi, 0), h - 1)
    xi = min(max(xi, 0), w - 1)
    m[yi, xi] = True
    yy, xx = np.nonzero(np.rot90(m, k % 4))
    return float(xx[0]), float(yy[0])


def rotate_item(part, deg, grip=None):
    """Rotate a part clockwise by a multiple of 90 and carry its grip along."""
    if deg % 90:
        raise ValueError(f"rotation {deg} is not a multiple of 90")
    k = (-(deg // 90)) % 4
    rgb = np.rot90(part["qrgb"], k)
    a = np.rot90(part["alpha"], k)
    g = grip if grip is not None else part.get("grip", (0.0, 0.0))
    gx, gy = rotate_point(g[0], g[1], part["ch"], part["cw"], k)
    return rgb, a, (gx, gy)


def resolve_sheet(root, arg, race, role):
    p = Path(arg)
    cands = [p] if p.is_file() else []
    cands += [root / "refs" / race / arg,
              root / "refs" / race / f"{arg}.jpg",
              root / "refs" / race / f"{arg}.png",
              root / "refs" / race / f"{role}_sheet.jpg",
              root / "refs" / race / f"{role}_sheet.png"]
    for c in cands:
        if c.is_file():
            return c
    raise SystemExit(f"sheet not found: {arg!r} (looked in refs/{race}/)")


def run_path(root, race, role):
    return root / "refs" / race / role / "run.yaml"


def work_dir(root, race, role):
    # The formal tree uses the asset-directory name, not the spec race id
    # (contracts/asset_alias.json maps hive -> swarm; verify_assets.py and
    # game/asset_board.py read the aliased dir).  Falls back to the raw race.
    alias_dir = {}
    alias = root / "contracts" / "asset_alias.json"
    if alias.is_file():
        try:
            alias_dir = (json.loads(alias.read_text())
                         .get("races", {}).get("asset_directories", {}))
        except Exception:
            alias_dir = {}
    return root / "assets" / "formal" / "enemies" / alias_dir.get(race, race) / role


def default_canvas(role):
    if role == "runner":
        return dict(body=[56, 40], bottom_body=36, margin=4,
                    dead=[64, 48], bottom_dead=44,
                    variant=[72, 52], variant_pad=4, variant_body_x=8)
    if role == "shooter":
        return dict(body=[48, 64], bottom_body=60, margin=4,
                    dead=[64, 48], bottom_dead=44,
                    variant=[128, 64], variant_pad=10, variant_body_x=24)
    return dict(body=[48, 64], bottom_body=60, margin=4,
                dead=[64, 48], bottom_dead=44,
                variant=[112, 96], variant_pad=10, variant_body_x=32)


# Roles that have a checked-in template under refs/rebels/<role>/run.yaml and
# therefore can be bootstrapped when a new race/role has no run config yet.
# A role absent from this set stays a loud hard stop (never guess a layout).
BOOTSTRAPPABLE_ROLES = {
    "runner", "shooter", "heavy", "melee", "shield", "flyer",
}


def load_run(root, race, role, sheet_arg=None):
    """Read refs/<race>/<role>/run.yaml, bootstrapping a known role layout.

    A brand-new race/role (e.g. xenos/shooter) has no run.yaml yet.  Rather than
    hard-stopping before the image model is even reached, copy the checked-in
    role template from refs/rebels/<role>/run.yaml and re-race it.  This keeps
    one source of truth for each layout (the rebels template) and zero drift
    against the six layout dicts.  A role with no template stays a hard stop.
    """
    path = run_path(root, race, role)
    if not path.is_file():
        template = ROOT / "refs" / "rebels" / role / "run.yaml"
        if role in BOOTSTRAPPABLE_ROLES and template.is_file():
            try:
                tpl = yaml.safe_load(template.read_text()) or {}
                data = {k: v for k, v in tpl.items() if k != "race"}
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(yaml.safe_dump(
                    dict(race=race, **data), sort_keys=False, allow_unicode=True))
                print(f"bootstrapped {race}/{role}: "
                      f"wrote {path.relative_to(root)}")
                print(f"  from template {template.relative_to(ROOT)} "
                      f"(hand_edited=false; colour edits are expected later)")
            except Exception as exc:
                raise SystemExit(
                    f"could not bootstrap {race}/{role} from role template: "
                    f"{exc}")
        else:
            raise SystemExit(
                f"run configuration missing: {path}\n"
                f"no bootstrappable role template for role {role!r} under\n"
                f"{ROOT / 'refs' / 'rebels' / role / 'run.yaml'}")
    data = yaml.safe_load(path.read_text()) or {}
    if not isinstance(data, dict):
        raise SystemExit(f"{path} is not a YAML mapping")
    for key in ("rows", "frames", "canvas"):
        if key not in data:
            raise SystemExit(f"{path}: required key {key!r} is missing")
    data = dict(data)
    data["race"], data["role"] = race, role
    data["canvas"] = dict(default_canvas(role), **(data.get("canvas") or {}))
    data.setdefault("hand_edited", False)
    data.setdefault("accent_hues", [330, 15])
    data.setdefault("min_area", MIN_AREA)
    data.setdefault("equipment", "helmet+item")
    data.setdefault("combos", [])
    data.setdefault("orientation", {})
    data.setdefault("frame_ms", 120)
    data.setdefault("runner_frame_ms", 90)
    data.setdefault("gif_scale", 4)
    data.setdefault("corpse_item", True)
    data.setdefault("absent_by_design", {})
    data.setdefault("item_role", {})
    data.setdefault("item_labels", {})
    if sheet_arg:
        data["_sheet_arg"] = sheet_arg
    return data


def sheet_path_for(root, run):
    arg = run.get("_sheet_arg") or run.get("sheet") or f"{run['role']}_sheet"
    return resolve_sheet(root, arg, run["race"], run["role"])


# ---------------------------------------------------------------------------
# stage 0 - segmentation
# ---------------------------------------------------------------------------

def segment_sheet(path, min_area):
    raw = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    med = median3(raw)
    h, w, _ = med.shape
    ring = np.concatenate([med[0], med[-1], med[:, 0], med[:, -1]])
    bg = np.median(ring, axis=0)
    d = np.sqrt(((med - bg) ** 2).sum(2))
    fg = d > BG_TOL
    fg[:2] = False
    fg[-2:] = False
    lab, areas, n = components(fg, min_area=min_area)
    objs = []
    for i in range(1, n + 1):
        if areas[i] < min_area:
            continue
        m = lab == i
        x0, y0, x1, y1 = bbox(m)
        # A generated sheet may draw faint cell borders that connect into one
        # object.  No real part covers most of the sheet, so drop such frames
        # and also anything with a hairline fill ratio.
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if bw >= 0.6 * w and bh >= 0.6 * h:
            continue
        if areas[i] / float(bw * bh) < 0.02:
            continue
        objs.append(dict(id=i, area=int(areas[i]), x0=x0, y0=y0, x1=x1, y1=y1,
                         w=x1 - x0 + 1, h=y1 - y0 + 1, mask=m, src=True))
    objs.sort(key=lambda o: (o["y0"], o["x0"]))
    return dict(med=med, bg=bg, bg_lum=float(luminance(bg)), lab=lab, objs=objs,
                H=h, W=w)


def crop_with_slack(seg, o, slack=CROP_SLACK):
    x0 = max(0, o["x0"] - slack)
    y0 = max(0, o["y0"] - slack)
    x1 = min(seg["W"] - 1, o["x1"] + slack)
    y1 = min(seg["H"] - 1, o["y1"] + slack)
    return dict(x0=x0, y0=y0, x1=x1, y1=y1, w=x1 - x0 + 1, h=y1 - y0 + 1)


def segmentation_preview(seg, assigned, path, run):
    img = Image.fromarray(np.clip(seg["med"], 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)
    for band in run["rows"]:
        lo, hi = band["y"]
        dr.rectangle([0, lo * seg["H"], seg["W"] - 1, hi * seg["H"]],
                     outline=(70, 70, 90), width=1)
    for name, o in assigned.items():
        cls = o["class"]
        col = {"body": (255, 90, 90), "corpse": (255, 150, 70),
               "helmet": (90, 210, 255), "item": (120, 255, 160)}.get(
                   cls, (230, 230, 230))
        c = crop_with_slack(seg, o)
        dr.rectangle([c["x0"], c["y0"], c["x1"], c["y1"]], outline=col, width=2)
        dr.text((c["x0"], max(0, c["y0"] - 12)), f"{name} [{cls}]", fill=col)
    img.save(path)


# ---------------------------------------------------------------------------
# stage 1 - ground shadow under any frame
# ---------------------------------------------------------------------------

def shadow_rows(mask, lum, bg_lum, allow_black):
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


def strip_shadow(rep, mask, lum, bg_lum, name, allow_black):
    rows = shadow_rows(mask, lum, bg_lum, allow_black)
    if not rows:
        note(rep, "shadow", name, "ground shadow", "none", "PASS",
             "bottom rows are neither a flat grey band nor a black slab wider "
             "than the ink above them")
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
    detail = (f"rows {rows[0]['y']}-{rows[-1]['y']} cut ({kind}, {len(rows)} "
              f"rows, {max(r['w'] for r in rows)} px wide); new bottom row "
              f"{new_bottom}")
    if residue:
        note(rep, "shadow", name, "shadow fully removed", f"{residue} px left",
             "FAIL", "тень не удалена полностью — перегенерировать кадр")
    else:
        note(rep, "shadow", name, "shadow fully removed", detail, "PASS")
    return out, rows


# ---------------------------------------------------------------------------
# stage 0b - detached feet and two poses in one component
# ---------------------------------------------------------------------------

def merge_near(rep, objs, gap=12):
    changed = True
    while changed:
        changed = False
        for i in range(len(objs)):
            for j in range(i + 1, len(objs)):
                a, b = objs[i], objs[j]
                dx = max(0, max(a["x0"], b["x0"]) - min(a["x1"], b["x1"]))
                dy = max(0, max(a["y0"], b["y0"]) - min(a["y1"], b["y1"]))
                if dx > gap or dy > gap or (dx > 0 and dy > 0):
                    continue
                if min(a["area"], b["area"]) > 0.30 * max(a["area"], b["area"]):
                    continue
                m = a["mask"] | b["mask"]
                x0, y0, x1, y1 = bbox(m)
                objs[i] = dict(id=a["id"], area=int(m.sum()), x0=x0, y0=y0,
                               x1=x1, y1=y1, w=x1 - x0 + 1, h=y1 - y0 + 1,
                               mask=m, src=False)
                objs.pop(j)
                note(rep, "segment", f"({a['x0']},{a['y0']})",
                     "split pose rejoined", f"+({b['x0']},{b['y0']})", "WARN",
                     "a detached foot was a second component; the gap is the "
                     "cast shadow, not a new pose")
                changed = True
                break
            if changed:
                break
    return objs


def narrow_cut(mask):
    ys, _ = np.nonzero(mask)
    if not len(ys):
        return None
    y0, y1 = int(ys.min()), int(ys.max())
    h = y1 - y0 + 1
    best = None
    for y in range(y0 + int(0.40 * h), y0 + int(0.80 * h) + 1):
        w = int(mask[y].sum())
        if w and (best is None or w < best[1]):
            best = (y, w)
    return best


def split_poses(rep, mask, upper, lower):
    cut = narrow_cut(mask)
    if cut is None:
        return None
    y, w = cut
    medw = float(np.median(mask.sum(1)[mask.sum(1) > 0]))
    if w > 0.40 * medw:
        note(rep, "segment", upper, "two poses overlap", f"waist {w} px",
             "WARN", "no row is narrow enough to be a contact; the component "
                     "is bound as one object and the second pose is a TODO")
        return None
    rows = np.arange(mask.shape[0])[:, None]
    top = largest(mask & (rows < y), min_area=200)
    bot = largest(mask & (rows >= y), min_area=200)
    if not top.any() or not bot.any():
        return None
    note(rep, "segment", upper, "two poses in one component", f"cut at y={y}",
         "WARN", "the poses touch at their narrowest row; the upper pose keeps "
                 "the rows above the cut")
    return top, bot


# ---------------------------------------------------------------------------
# stage 0c - positional binding
# ---------------------------------------------------------------------------

def cluster_rows(objs):
    """Group band objects into visual rows (top-to-bottom), x-sorted within a row."""
    if not objs:
        return []
    objs = sorted(objs, key=lambda o: (o["y0"] + o["y1"]) / 2.0)
    med_h = float(np.median([o["h"] for o in objs]))
    tol = max(8.0, 0.35 * med_h)
    clusters = [[objs[0]]]
    prev_c = (objs[0]["y0"] + objs[0]["y1"]) / 2.0
    for o in objs[1:]:
        c = (o["y0"] + o["y1"]) / 2.0
        if c - prev_c > tol:
            clusters.append([o])
        else:
            clusters[-1].append(o)
        prev_c = c
    for cl in clusters:
        cl.sort(key=lambda o: o["x0"])
    return clusters


def bind(rep, run, seg):
    asg, used = {}, set()
    for band in run["rows"]:
        lo, hi = band["y"]
        sel = [o for o in seg["objs"] if lo <= o["y0"] / seg["H"] < hi]
        slots = band["slots"]
        pair = band.get("split")
        if pair and sel:
            sel.sort(key=lambda o: o["x0"])
            o = sel[0]
            halves = split_poses(rep, o["mask"], pair[0], pair[1])
            if halves is not None:
                top, bot = halves
                o["mask"] = top
                o.update(zip(("x0", "y0", "x1", "y1"), bbox(top)))
                o["w"], o["h"] = o["x1"] - o["x0"] + 1, o["y1"] - o["y0"] + 1
                bx0, by0, bx1, by1 = bbox(bot)
                seg["objs"].append(dict(id=-len(seg["objs"]), area=int(bot.sum()),
                                        x0=bx0, y0=by0, x1=bx1, y1=by1,
                                        w=bx1 - bx0 + 1, h=by1 - by0 + 1,
                                        mask=bot, src=False))
                sel = [o] + [x for x in seg["objs"]
                             if x["id"] < 0 and x["y0"] == by0]
        if band.get("group_by") == "aspect":
            groups = []
            for s in slots:
                if groups and groups[-1][0]["class"] == s["class"]:
                    groups[-1].append(s)
                else:
                    groups.append([s])
            clusters = cluster_rows(sel)
            if (len(clusters) == len(groups)
                    and all(len(cl) == len(g) for cl, g in zip(clusters, groups))):
                sel = [o for cl in clusters for o in cl]
            else:
                helmets = sorted([o for o in sel if o["w"] <= 1.4 * o["h"]],
                                 key=lambda o: o["x0"])
                items = sorted([o for o in sel if o["w"] > 1.4 * o["h"]],
                               key=lambda o: o["x0"])
                sel = helmets + items
        else:
            sel.sort(key=lambda o: o["x0"])
        if len(sel) != len(slots):
            note(rep, "segment", "sheet", "band composition",
                 f"y{band['y']}: {len(sel)} objects for {len(slots)} slots",
                 "WARN", "positional binding uses the objects found; a missing "
                         "slot is a TODO, an extra object is left unbound")
        for slot, o in zip(slots, sel):
            rec = dict(o)
            rec["class"] = slot["class"]
            rec["slot"] = slot["id"]
            asg[slot["id"]] = rec
            used.add(id(o))
    rest = [o for o in seg["objs"] if id(o) not in used]
    if rest:
        note(rep, "segment", "sheet", "unbound objects", len(rest), "WARN",
             ", ".join(f"{o['w']}x{o['h']} at ({o['x0']},{o['y0']})"
                       for o in rest[:4]))
    return asg


# ---------------------------------------------------------------------------
# stage 2 - block-majority downscale
# ---------------------------------------------------------------------------

def body_scale(run, crops, names):
    bw, _bh = run["canvas"]["body"]
    bottom = run["canvas"]["bottom_body"]
    m = run["canvas"].get("margin", MARGIN)
    s = min(min((bw - 2 * m) / crops[n]["sw"],
                (bottom - m + 1) / crops[n]["sh"]) for n in names)
    return min(s, 1.0)


def corpse_head_right(rgb, mask):
    """Which end of a lying body carries the head.

    The helmet band is the brightest area, but a plateau of identical pixels
    breaks a strict percentile test, so compare the mean luminance of the two
    end thirds instead.
    """
    ys, xs = np.nonzero(mask)
    lo, hi = int(xs.min()), int(xs.max())
    span = max(1, hi - lo + 1)
    left = mask.copy()
    left[:, lo + span // 3:] = False
    right = mask.copy()
    right[:, :hi - span // 3 + 1] = False
    lum = luminance(rgb)
    lv = float(lum[left].mean()) if left.any() else 0.0
    rv = float(lum[right].mean()) if right.any() else 0.0
    return rv > lv


def downscale_parts(rep, run, seg, asg):
    """Downscale every bound object; bodies onto canvases, parts on own bbox."""
    cw_, ch_ = run["canvas"]["body"]
    bottom = run["canvas"]["bottom_body"]
    dw_, dh_ = run["canvas"]["dead"]
    dbottom = run["canvas"]["bottom_dead"]
    m = run["canvas"].get("margin", MARGIN)

    crops = {}
    for slot, o in asg.items():
        c = crop_with_slack(seg, o)
        rgb = seg["med"][c["y0"]:c["y1"] + 1, c["x0"]:c["x1"] + 1].copy()
        mask = o["mask"][c["y0"]:c["y1"] + 1, c["x0"]:c["x1"] + 1]
        rgb[~mask] = 0
        x0, y0, x1, y1 = bbox(mask)
        crops[slot] = dict(rgb=rgb[y0:y1 + 1, x0:x1 + 1].copy(),
                           mask=mask[y0:y1 + 1, x0:x1 + 1].copy(),
                           sw=x1 - x0 + 1, sh=y1 - y0 + 1)

    bodies = [s for s, o in asg.items()
              if o["class"] in ("body", "corpse") and s in crops]
    moving = [s for s in bodies if asg[s]["class"] == "body"]
    if not moving:
        raise SystemExit("no body frames bound; the run.yaml rows do not match "
                         "the sheet")
    s_body = body_scale(run, crops, moving)
    note(rep, "scale", "sheet", "body scale", f"{s_body:.4f}", "PASS",
         f"canvas {cw_}x{ch_}, floor row {bottom}")
    s_dead = s_body
    if "dead" in crops:
        s_dead = min((dw_ - 2 * m) / crops["dead"]["sw"],
                     (dbottom - m + 1) / crops["dead"]["sh"], 1.0)
        note(rep, "scale", "sheet", "corpse scale", f"{s_dead:.4f}", "PASS")

    helmets = [s for s, o in asg.items() if o["class"] == "helmet"]
    items = [s for s, o in asg.items() if o["class"] == "item"]
    s_helmet = s_item = None
    if helmets:
        ref = helmets[len(helmets) // 2]
        s_helmet = min(run["helmet_h_frac"] * (bottom - m + 1)
                       / crops[ref]["sh"],
                       (run["helmet_max_w"] - 2 * PART_PAD) / crops[ref]["sw"])
        note(rep, "scale", "sheet", "helmet scale", f"{s_helmet:.4f}", "PASS",
             "own factor: the sheet draws helmets at a larger zoom than bodies")
    if items:
        # One shared scale keeps every weapon at the same zoom, but it must
        # satisfy item_max_w / item_h_frac for *all* items, not just the first:
        # a wider weapon drawn in the sheet would otherwise overshoot the cap
        # and no longer fit beside the corpse on the variant canvas.
        max_sw = max(crops[s]["sw"] for s in items)
        max_sh = max(crops[s]["sh"] for s in items)
        s_item = min(run["item_h_frac"] * (bottom - m + 1) / max_sh,
                     (run["item_max_w"] - 2 * PART_PAD) / max_sw)
        note(rep, "scale", "sheet", "item scale", f"{s_item:.4f}", "PASS",
             "own factor: items are drawn at a larger zoom than bodies")

    parts = {}
    for slot, o in asg.items():
        if slot not in crops:
            continue
        cls = o["class"]
        c = crops[slot]
        if cls == "corpse":
            s, cw, ch, bot = s_dead, dw_, dh_, dbottom
        elif cls == "body":
            s, cw, ch, bot = s_body, cw_, ch_, bottom
        elif cls == "helmet":
            s, cw, ch, bot = s_helmet, None, None, None
        else:
            s, cw, ch, bot = s_item, None, None, None
        sub, sm = c["rgb"], c["mask"]
        mirrored = False
        if cls == "corpse":
            mirrored = corpse_head_right(sub, sm)
            if mirrored:
                sub, sm = sub[:, ::-1], sm[:, ::-1]
                note(rep, "scale", slot, "corpse orientation",
                     "head was on the right, mirrored", "PASS",
                     "the head ends on the left, as the role contract asks")
            else:
                note(rep, "scale", slot, "corpse orientation",
                     "head already on the left", "PASS")
        drgb, da, _ = block_majority(sub, sm, s)
        iy, ix = np.nonzero(da)
        if iy.size == 0:
            note(rep, "scale", slot, "downscale",
                 f"{sm.shape[1]}x{sm.shape[0]} -> empty", "FAIL",
                 "block-majority left no pixels at the target scale")
            continue
        drgb = drgb[iy.min():iy.max() + 1, ix.min():ix.max() + 1]
        da = da[iy.min():iy.max() + 1, ix.min():ix.max() + 1]
        item_kind = (run.get("item_kind") or {}).get(slot)
        if cls in ("body", "corpse", "helmet") or item_kind == "shield":
            # Block-majority can drop a pixel surrounded by ink, leaving a
            # transparent island inside the shape.  The silhouette must be
            # hole-free, so repaint such islands with the modal boundary
            # colour (a real part colour, so the palette keeps 5 entries).
            da, drgb, nfilled = fill_holes(da, drgb)
            if nfilled:
                note(rep, "scale", slot, "enclosed transparency",
                     f"{nfilled} px filled", "PASS",
                     "block-majority dropped interior pixels; repainted with "
                     "the boundary colour so the silhouette has no holes")
        dskin = downscale_mask(skin_mask(sub, sm), s,
                               box=(0, sm.shape[0] - 1, 0, sm.shape[1] - 1))
        if mirrored:
            dskin = dskin[:, ::-1]
        rec = dict(slot=slot, cls=cls, scale=s, src_px=int(sm.sum()),
                   dst_px=int(da.sum()), head_right=bool(mirrored))
        if cw is None:
            pw, ph = drgb.shape[1] + 2 * PART_PAD, drgb.shape[0] + 2 * PART_PAD
            crgb = np.zeros((ph, pw, 3), np.uint8)
            ca = np.zeros((ph, pw), bool)
            crgb[PART_PAD:PART_PAD + drgb.shape[0],
                 PART_PAD:PART_PAD + drgb.shape[1]] = drgb
            ca[PART_PAD:PART_PAD + da.shape[0],
               PART_PAD:PART_PAD + da.shape[1]] = da
            rec.update(rgb=crgb, alpha=ca, skin=np.zeros((ph, pw), bool),
                       cw=pw, ch=ph)
        else:
            crgb, ca, px, py = fit_canvas(drgb, da, cw, ch, bot)
            cs = np.zeros((ch, cw), bool)
            cs[py:py + dskin.shape[0], px:px + dskin.shape[1]] = dskin
            rec.update(rgb=crgb, alpha=ca, skin=cs, cw=cw, ch=ch,
                       ox=px, oy=py)
        parts[slot] = rec
        note(rep, "scale", slot, "downscale",
             f"{sm.shape[1]}x{sm.shape[0]} -> {drgb.shape[1]}x{drgb.shape[0]}"
             f" ({s:.4f})", "PASS")
    return parts


# ---------------------------------------------------------------------------
# stage 3 - one global 5-colour palette
# ---------------------------------------------------------------------------

def build_role_palette(rep, parts, accent_hues):
    cols, wts = [], []
    for p in parts.values():
        pix = p["rgb"][p["alpha"]]
        if not len(pix):
            continue
        uq, ct = np.unique(pix, axis=0, return_counts=True)
        cols.extend(uq.astype(float))
        wts.extend(ct.astype(float))
    cols, wts = agglomerate(cols, wts)
    total = float(sum(wts))
    keep = [i for i in range(len(cols)) if wts[i] >= max(3.0, 0.001 * total)]
    if len(keep) < 5:
        keep = list(range(len(cols)))
    order = sorted(keep, key=lambda i: float(luminance(cols[i])))
    outline = cols[order[0]]
    highlight = cols[order[-1]]
    pool = order[1:-1]
    reds = [i for i in pool if red_hue(float(hue_of(cols[i])), accent_hues)]
    wmax = max((wts[i] for i in reds), default=0.0)
    reds = [i for i in reds if wts[i] >= 0.10 * wmax
            and luminance(cols[i]) >= 25]
    if reds:
        accent = cols[max(reds, key=lambda i: float(saturation(cols[i])))]
    elif pool:
        accent = cols[max(pool, key=lambda i: float(saturation(cols[i])))]
        note(rep, "palette", "role", "accent fallback", "no red cluster",
             "WARN", "no cluster inside the allowed accent spectrum; the most "
                     "saturated mid colour is used instead")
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


def recolor_offhue(rep, parts, pal, accent_hues):
    """Bright saturated clusters outside the role spectrum become accent.

    Dark saturated pixels are shading (a near-black outline reads as a blue hue
    at low luminance); a glow is a *bright* cluster, so luminance and cluster
    weight both gate the rule.
    """
    accent = pal["accent"].astype(int)
    moved = 0
    for slot, p in parts.items():
        a = p["alpha"]
        if not a.any():
            continue
        hue = hue_of(p["rgb"])
        sat = saturation(p["rgb"])
        lum = luminance(p["rgb"])
        inside = np.array([red_hue(float(h), accent_hues) for h in hue.ravel()])
        inside = inside.reshape(hue.shape)
        glow = a & (sat > 0.45) & (lum >= GLOW_MIN_LUM) & ~inside
        if not glow.any():
            continue
        uq, ct = np.unique(p["rgb"][glow], axis=0, return_counts=True)
        keep = ct >= max(6.0, 0.005 * float(a.sum()))
        if not keep.any():
            continue
        chosen = np.zeros(glow.shape, bool)
        for c in uq[keep]:
            chosen |= glow & np.all(p["rgb"] == c, axis=2)
        p["rgb"] = p["rgb"].copy()
        p["rgb"][chosen] = accent.astype(np.uint8)
        moved += int(chosen.sum())
        note(rep, "palette", slot, "off-spectrum glow", f"{int(chosen.sum())} px",
             "WARN", "a bright cluster outside the accent spectrum is recoloured "
                     "to accent, not given a sixth palette entry")
    return moved




# ---------------------------------------------------------------------------
# stage 4 - temporary part names, files and the parts proposal
# ---------------------------------------------------------------------------

def assign_temp_names(run, parts):
    """body_00.., helmet_00.., item_00.. in run.yaml order, not by class alone."""
    order, mapping = [], {}
    seq = {"body": 0, "helmet": 0, "item": 0}
    for frame in run["frames"]:
        if frame in parts and parts[frame]["cls"] in ("body", "corpse"):
            tmp = f"body_{seq['body']:02d}"
            seq["body"] += 1
            mapping[tmp] = frame
            order.append(tmp)
    for cls in ("helmet", "item"):
        for slot in sorted(parts):
            if parts[slot]["cls"] == cls:
                tmp = f"{cls}_{seq[cls]:02d}"
                seq[cls] += 1
                mapping[tmp] = slot
                order.append(tmp)
    return order, mapping


def part_summary(p, pal):
    """One-line description a human checks without opening the PNG."""
    a = p["alpha"]
    ys, xs = np.nonzero(a)
    w, h = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
    used = {}
    for key in ROLES:
        c = np.array(pal[key], int)
        used[key] = int((np.abs(p["qrgb"].astype(int) - c).sum(2) < 8)[a].sum())
    top = sorted(used.items(), key=lambda kv: -kv[1])
    shares = ", ".join(f"{k} {100 * v / max(1, int(a.sum())):.0f}%"
                       for k, v in top[:3] if v)
    thick = 0
    for x in range(int(xs.min()), int(xs.max()) + 1):
        col = np.nonzero(a[:, x])[0]
        if not len(col):
            continue
        run = best = 1
        for i in range(1, len(col)):
            run = run + 1 if col[i] == col[i - 1] + 1 else 1
            best = max(best, run)
        thick = max(thick, best)
    ratio = w / max(1, h)
    shape = "wide" if ratio > 1.6 else "tall" if ratio < 0.65 else "compact"
    return f"{w}x{h} {shape}, thickest run {thick} px, {shares}", [w, h]


def save_temp_parts(out, parts, order):
    pdir = out / "phase_a" / "parts"
    pdir.mkdir(parents=True, exist_ok=True)
    for tmp in order:
        p = parts[tmp]
        im = np.zeros((p["ch"], p["cw"], 4), np.uint8)
        im[..., :3] = p["qrgb"]
        im[..., 3] = np.where(p["alpha"], 255, 0).astype(np.uint8)
        Image.fromarray(im, "RGBA").save(pdir / f"{tmp}.png")


def build_parts_proposal(rep, run, out, parts, order, pal):
    entries = []
    for tmp in order:
        p = parts[tmp]
        summary, size = part_summary(p, pal)
        role = {"body": "body", "corpse": "corpse", "helmet": "helmet"}.get(
            p["cls"])
        if p["cls"] == "item":
            role = (run.get("item_role") or {}).get(p["slot"], "weapon_melee")
        name = (run.get("item_labels") or {}).get(p["slot"], p["slot"])
        entries.append({
            "temp_id": tmp,
            "class": p["cls"],
            "slot": p["slot"],
            "name": name,
            "role_of_part": role,
            "pixel_size": size,
            "notable_features": summary,
            "file": f"phase_a/parts/{tmp}.png",
        })
        note(rep, "parts", tmp, "saved", f"{size[0]}x{size[1]}", "PASS")
    payload = {
        "race": run["race"], "role": run["role"], "sheet": run.get("sheet"),
        "status": "proposal",
        "note": ("PROJECT, not truth.  Rename a part by editing `name`; phase B "
                 "writes parts/<name>.png.  `notable_features` is the evidence "
                 "for accepting the name."),
        "parts": entries,
    }
    return entries, payload


# ---------------------------------------------------------------------------
# stage 5 - anchor proposal
# ---------------------------------------------------------------------------

def head_anchor(alpha):
    hd = head_box(alpha)
    if not hd:
        return None
    return {"value": [int(hd["x0"]), int(hd["y0"]), int(hd["x1"]),
                      int(hd["y1"])],
            "confidence": "high",
            "rationale": "top blob down to the first neck pinch above the "
                         "shoulders"}


def body_anchors(p, run):
    a, skin = p["alpha"], p["skin"]
    ys, _ = np.nonzero(a)
    top, bot = int(ys.min()), int(ys.max())
    height = bot - top + 1
    hd = head_box(a)
    out = {"mode": "grip"}
    head = head_anchor(a)
    if head:
        out["head"] = head
        out["head_cx"] = round(float(head["value"][0] + head["value"][2]) / 2.0,
                               2)
    if run.get("equipment") == "none":
        out["mode"] = "quadruped"
        cols_x = np.nonzero(a[bot])[0]
        out["paws"] = {"value": [[int(cols_x.min()), bot],
                                 [int(cols_x.max()), bot]],
                       "confidence": "high",
                       "rationale": "the lowest ink row carries the ground "
                                    "contact"}
        lp = luminance(p["qrgb"])
        bright = a & (lp > np.percentile(lp[a], 97))
        if bright.any():
            bx = float(np.nonzero(bright)[1].mean())
            by = float(np.nonzero(bright)[0].mean())
            out["head_side"] = "right" if bx > p["cw"] / 2 else "left"
            out["mouth"] = {"value": [round(bx, 1), round(by, 1)],
                            "confidence": "high",
                            "rationale": "the brightest cluster is the teeth end"}
            out["confidence"] = "high"
            out["rationale"] = "quadruped: paws plus the bright teeth cluster"
        else:
            out["head_side"] = "unknown"
            out["mouth"] = {"value": [p["cw"] / 2.0, float(top)],
                            "confidence": "low",
                            "rationale": "no bright cluster; the head end is a "
                                         "guess"}
            out["confidence"] = "low"
            out["rationale"] = "the head end of this quadruped is unreadable"
        return out
    bl = fist_blobs(a, skin, hd)
    if bl:
        if p["slot"].startswith("attack_overhead"):
            fist = min(bl, key=lambda b: b["y0"])
            out["mode"] = "overhead"
            out["fist"] = {"value": [float(fist["cx"]), float(fist["cy"])],
                           "confidence": "high",
                           "rationale": "highest skin blob above the crown"}
            out["item_anchor"] = {
                "value": [float(fist["cx"]), float(fist["cy"])],
                "confidence": "high",
                "rationale": "the raised fist holds the item, pointing up"}
        elif p["slot"].startswith("attack"):
            fist = max(bl, key=lambda b: b["x1"])
            out["mode"] = "palm"
            out["palm"] = {"value": [float(fist["x1"]), float(fist["cy"])],
                           "confidence": "high",
                           "rationale": "forward skin blob is the extended palm"}
            out["fist"] = {"value": [float(fist["cx"]), float(fist["cy"])],
                           "confidence": "high",
                           "rationale": "centre of the same blob"}
            out["item_anchor"] = {
                "value": [float(fist["x1"]), float(fist["cy"])],
                "confidence": "high",
                "rationale": "the item points forward from the palm"}
        else:
            hands = sorted(bl, key=lambda b: -b["area"])[:2]
            fx = float(np.mean([h["cx"] for h in hands]))
            fy = float(np.mean([h["cy"] for h in hands]))
            out["fist"] = {"value": [fx, fy], "confidence": "high",
                           "rationale": "mean of the two largest skin blobs"}
            out["item_anchor"] = {
                "value": [fx, fy], "confidence": "high",
                "rationale": "the item is held at the chest fists"}
        out["hand_zone"] = {
            "value": [float(min(b["x0"] for b in bl)) - 1,
                      float(min(b["y0"] for b in bl)) - 1,
                      float(max(b["x1"] for b in bl)) + 1,
                      float(max(b["y1"] for b in bl)) + 1],
            "confidence": "high",
            "rationale": "box around every skin blob"}
        conf = "high"
        why = "fists come from skin blobs"
    else:
        # No skin: gloves hide the hands.  Each attack pose has one unambiguous
        # extremity, so use that instead of the chest edge.
        xs_all = np.nonzero(a.any(0))[0]
        if p["slot"].startswith("attack_overhead"):
            top_band = a[top:top + max(1, int(0.08 * height))]
            yy, xx = np.nonzero(top_band)
            fx = float(xx.mean()) if len(xx) else float(a.shape[1] / 2)
            fy = float(top)
            out["mode"] = "overhead"
            why = ("no skin blob; the topmost ink above the crown is the "
                   "raised fist")
            out["fist"] = {"value": [fx, fy], "confidence": "low",
                           "rationale": why}
            out["item_anchor"] = {"value": [fx, fy], "confidence": "low",
                                  "rationale": why}
            out["hand_zone"] = {"value": [fx - 2, fy, fx + 2, fy + 3],
                                "confidence": "low",
                                "rationale": "fallback box at the topmost ink"}
        elif p["slot"].startswith("attack"):
            band = a[top:top + max(1, int(0.60 * height))]
            yy, xx = np.nonzero(band)
            k = int(np.argmax(xx)) if len(xx) else 0
            fx = float(xx[k]) if len(xx) else float(xs_all.max())
            fy = float(yy[k] + top) if len(yy) else float(top)
            out["mode"] = "palm"
            why = ("no skin blob; the frontmost ink of the upper body is the "
                   "extended hand")
            out["fist"] = {"value": [fx, fy], "confidence": "low",
                           "rationale": why}
            out["palm"] = {"value": [fx, fy], "confidence": "low",
                           "rationale": why}
            out["item_anchor"] = {"value": [fx, fy], "confidence": "low",
                                  "rationale": why}
            out["hand_zone"] = {"value": [fx - 2, fy - 2, fx + 1, fy + 2],
                                "confidence": "low",
                                "rationale": "fallback box at the frontmost ink"}
        else:
            row = int(top + 0.45 * height)
            rx = np.nonzero(a[row])[0]
            front = int(rx.max()) if len(rx) else int(a.sum(1).argmax())
            why = ("no skin blob; the front edge of the chest band is a "
                   "geometric fallback")
            out["fist"] = {"value": [float(front - 2), float(row)],
                           "confidence": "low", "rationale": why}
            out["item_anchor"] = {"value": [float(front - 2), float(row)],
                                  "confidence": "low", "rationale": why}
            out["hand_zone"] = {"value": [float(front - 3), float(row - 2),
                                          float(front), float(row + 2)],
                                "confidence": "low",
                                "rationale": "fallback box at the front edge"}
        conf = "low"
    fa = forearm_box(a, skin, hd, height)
    if fa:
        out["forearm"] = {"value": [float(v) for v in fa["box"]],
                          "confidence": conf,
                          "rationale": "wrist to elbow along the forward arm"}
        out["forearm_centre"] = {
            "value": [round(float(fa["centre"][0]), 2),
                      round(float(fa["centre"][1]), 2)],
            "confidence": conf,
            "rationale": "midpoint of the forearm box"}
        near = max(bl, key=lambda b: b["x1"]) if bl else None
        if near:
            out["near_hand"] = {
                "value": [float(near["x0"]), float(near["y0"]),
                          float(near["x1"]), float(near["y1"])],
                "confidence": "high",
                "rationale": "forward skin blob"}
        elif fa.get("hand"):
            out["near_hand"] = {"value": [float(v) for v in fa["hand"]],
                                "confidence": conf,
                                "rationale": "geometric wrist column"}
        out["forearm_front"] = float(out["forearm"]["value"][2])
    if head:
        out["helmet_seat"] = {
            "value": list(head["value"]), "confidence": "high",
            "rationale": "the helmet rim must rest on this crown and the "
                         "shoulders below it"}
    out["confidence"] = conf
    out["rationale"] = why
    return out


def corpse_anchors(p):
    a = p["alpha"]
    ys, xs = np.nonzero(a)
    lo, hi = int(xs.min()), int(xs.max())
    top, bot = int(ys.min()), int(ys.max())
    src = "right" if p.get("head_right") else "left"
    out = {
        "mode": "floor",
        "head_side": "left",
        "head_source_side": src,
        "head": {"value": [float(lo), float(top),
                           float(lo + 0.22 * (hi - lo)), float(bot)],
                 "confidence": "high",
                 "rationale": "the head band sits at the left end after the "
                              "mirror; the body is wider than tall"},
        "grip": {"value": [float(lo + 0.62 * (hi - lo)), float(bot)],
                 "confidence": "low",
                 "rationale": "a corpse holds nothing; this is where a hand "
                              "would rest on the floor"},
        "item_anchor": {"value": [float(hi + 2), float(bot)],
                        "confidence": "high",
                        "rationale": "a dropped item lies on the floor past "
                                     "the feet"},
        "confidence": "high",
        "rationale": f"corpse: the head end came from the {src} of the sheet",
    }
    return out


def helmet_anchors(parts, order):
    """Per helmet: the point on the helmet that must coincide with the body's
    head centre.  The default is the rim centre (bottom ink row on the head
    centre x) - that reproduces the historical seating.  Asymmetric helmets
    (crest, visor, spikes) shift this anchor in the approved file.
    """
    out = {}
    for tmp in order:
        p = parts[tmp]
        if p["cls"] != "helmet":
            continue
        b = ink_bounds(p["alpha"])
        if b is None:
            continue
        ci0, ci1, hi1 = b[2], b[3], b[1]
        out[tmp] = {
            "head": {"value": [round((ci0 + ci1) / 2.0, 2),
                               round(float(hi1), 2)],
                     "confidence": "high",
                     "rationale": "rim centre (bottom ink row on the head "
                                  "centre x); move for asymmetric helmets "
                                  "(crest/visor/spikes)"},
            "size": [int(ci1 - ci0 + 1), int(hi1 - b[0] + 1)],
        }
    return out


def weapon_anchors(run, parts, order):
    out = {}
    for tmp in order:
        p = parts[tmp]
        if p["cls"] != "item":
            continue
        role = (run.get("item_role") or {}).get(p["slot"], "weapon_melee")
        label = (run.get("item_labels") or {}).get(p["slot"], p["slot"])
        ys, xs = np.nonzero(p["alpha"])
        size = [int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]
        if role == "shield":
            gx = float((xs.min() + xs.max()) / 2)
            gy = float((ys.min() + ys.max()) / 2)
            out[tmp] = {
                "kind": "shield", "label": label,
                "grip": {"value": [round(gx, 2), round(gy, 2)],
                         "confidence": "high",
                         "rationale": "a shield is strapped by its centre"},
                "size": size,
                "fill": round(float(p["alpha"].sum()
                                    / max(1, size[0] * size[1])), 3)}
        elif role == "weapon_ranged":
            g = weapon_grip(p["alpha"])
            out[tmp] = {
                "kind": "ranged", "label": label,
                "grip": {"value": [round(float(g["grip"][0]), 2),
                                   round(float(g["grip"][1]), 2)],
                         "confidence": "low",
                         "rationale": "trigger area of the massive lower "
                                      "element; the reference is partly "
                                      "occluded"},
                "fore": {"value": [round(float(g["fore"][0]), 2),
                                   round(float(g["fore"][1]), 2)],
                         "confidence": "low",
                         "rationale": "fore-end of the barrel"},
                "size": size}
        else:
            g = item_grip(p["alpha"])
            out[tmp] = {
                "kind": "melee", "label": label,
                "grip": {"value": [round(float(g["grip"][0]), 2),
                                   round(float(g["grip"][1]), 2)],
                         "confidence": "high",
                         "rationale": "the thinner cross-section is the handle"},
                "handle_left": bool(g["handle_left"]),
                "size": size}
    return out


def head_center_of(entry):
    """Return the head centre as [x, y], whether entry is a box or a point."""
    v = aval(entry)
    if not v:
        return None
    if len(v) >= 4:
        return [(v[0] + v[2]) / 2.0, (v[1] + v[3]) / 2.0]
    return [v[0], v[1]]


def _pt(v):
    return [round(float(x), 2) for x in v] if v else None


def slim_anchors(full):
    """The reviewable proposal carries ONLY the human coordinates.

    What stays per frame: head centre and the item anchor.  Per ranged weapon:
    grip and fore (дульный срез = the shot spawn point).  Everything else
    (boxes, zones, confidence, rationale) is derived again from the parts when
    the file is read back, so it is not stored.
    """
    frames = {}
    for slot, fc in full.get("frames", {}).items():
        s = {}
        hc = head_center_of(fc.get("head"))
        if hc:
            s["head"] = _pt(hc)
        ia = aval(fc.get("item_anchor"))
        if ia:
            s["item_anchor"] = _pt(ia)
        frames[slot] = s
    weapons = {}
    for tmp, w in full.get("weapons", {}).items():
        ws = {}
        g = aval(w.get("grip"))
        if g:
            ws["grip"] = _pt(g)
        f = aval(w.get("fore"))
        if f:
            ws["fore"] = _pt(f)
        weapons[tmp] = ws
    helmets = {}
    for tmp, h in full.get("helmets", {}).items():
        hd = aval(h.get("head"))
        if hd:
            helmets[tmp] = {"head": _pt(hd)}
    out = {k: full[k] for k in ("race", "role", "sheet", "source")
           if k in full}
    out["frames"] = frames
    out["weapons"] = weapons
    if helmets:
        out["helmets"] = helmets
    return out


def derive_frame_anchor(p, s, run):
    """Rebuild an assembly-ready frame anchor from the slim user edit.

    The heavy geometry (head box, hand zone, forearm) is recomputed from the
    part; only the head centre and the item anchor come from the approved file.
    """
    if p.get("skin") is None:
        p["skin"] = skin_mask(p["qrgb"], p["alpha"])
    fc = corpse_anchors(p) if p["cls"] == "corpse" else body_anchors(p, run)
    head_pt = s.get("head")
    if head_pt:
        h = aval(fc.get("head"))
        if h and len(h) >= 4:
            w = (h[2] - h[0]) / 2.0
            hgt = h[3] - h[1]
            # The approved value is a head CENTRE (X, Y); the boxes keep the
            # part's width and height but are recentred so that the approved Y
            # actually moves the helmet, not just the X cross.
            fc["head"] = {"value": [head_pt[0] - w, head_pt[1] - hgt / 2.0,
                                    head_pt[0] + w, head_pt[1] + hgt / 2.0],
                          "confidence": "high",
                          "rationale": "approved head centre"}
            if fc.get("head_cx") is not None:
                fc["head_cx"] = round(float(head_pt[0]), 2)
            # The approved head centre is a POINT (the neck on headless
            # bodies).  Keep the helmet seat a point too: helmet_at places the
            # helmet jaw anchor exactly on it, so the helmet grows upward.
            fc["helmet_seat"] = {
                "value": [float(head_pt[0]), float(head_pt[1])],
                "confidence": "high",
                "rationale": "approved head centre"}
    item_pt = s.get("item_anchor")
    if item_pt:
        v = [float(item_pt[0]), float(item_pt[1])]
        it = {"value": v, "confidence": "high",
              "rationale": "approved item anchor"}
        fc["item_anchor"] = it
        if fc.get("mode") in ("grip", "overhead"):
            fc["fist"] = it
        else:
            fc["palm"] = it
            fc["fist"] = it
    return fc


def derive_weapon_anchor(run, tmp, p, s):
    """Rebuild an assembly-ready weapon anchor from the slim user edit."""
    w = weapon_anchors(run, {tmp: p}, [tmp]).get(tmp, {})
    for key in ("grip", "fore"):
        if s.get(key):
            w[key] = {"value": [float(s[key][0]), float(s[key][1])],
                      "confidence": "high", "rationale": "approved"}
    return w


def derive_helmet_anchor(p, s):
    """Rebuild an assembly-ready helmet anchor from the slim user edit."""
    h = {}
    if s.get("head"):
        h["head"] = {"value": [float(s["head"][0]), float(s["head"][1])],
                     "confidence": "high", "rationale": "approved"}
    return h


def derive_anchors(run, parts, tid_of, slim):
    """Reconstitute the full anchor maps from the slim approved file."""
    rev = {v: k for k, v in (tid_of or {}).items()}
    out = {"frames": {}, "weapons": {}, "helmets": {}}
    for slot, s in (slim.get("frames") or {}).items():
        bt = part_for(parts, slot)
        if bt is None:
            continue
        out["frames"][slot] = derive_frame_anchor(parts[bt], s, run)
    for key, s in (slim.get("weapons") or {}).items():
        name = key if key in parts else rev.get(key)
        p = parts.get(name)
        if p is None or p["cls"] != "item":
            out["weapons"][key] = s
        else:
            out["weapons"][key] = derive_weapon_anchor(run, key, p, s)
    helm_parts = {k: p for k, p in parts.items() if p["cls"] == "helmet"}
    defaults = helmet_anchors(parts, sorted(helm_parts))
    approved = slim.get("helmets") or {}
    if not approved:
        out["helmets"] = defaults
    else:
        for key, h in defaults.items():
            out["helmets"][key] = h
        for key, s in approved.items():
            name = key if key in helm_parts else rev.get(key)
            p = helm_parts.get(name)
            if p is not None:
                out["helmets"][key] = derive_helmet_anchor(p, s)
            else:
                out["helmets"][key] = s
    return out


def write_anchors_proposal(run, out, parts, order, sheet_name):
    frames, questions = {}, []
    for tmp in order:
        p = parts[tmp]
        if p["cls"] == "corpse":
            fc = corpse_anchors(p)
        elif p["cls"] == "body":
            fc = body_anchors(p, run)
        else:
            continue
        frames[p["slot"]] = fc
        if fc.get("confidence") == "low":
            questions.append({
                "about": f"frame {p['slot']}",
                "why": fc.get("rationale", ""),
                "options": ["accept the geometric estimate",
                            "move the fist / item anchor by hand"],
            })
    weapons = weapon_anchors(run, parts, order)
    for tmp, w in weapons.items():
        g = w.get("grip") or {}
        if g.get("confidence") == "low":
            questions.append({
                "about": f"weapon {tmp} ({w.get('label')})",
                "why": g.get("rationale", ""),
                "options": ["accept the estimated grip",
                            "move the grip point by hand"],
            })
    helmets = helmet_anchors(parts, order)
    payload = {
        "race": run["race"], "role": run["role"], "sheet": sheet_name,
        "source": "proposal",
        "anchor_rule": run.get("anchor_rule", ""),
        "canvas": run["canvas"],
        "equipment": run.get("equipment", "helmet+item"),
        "combos": run.get("combos", []),
        "orientation": run.get("orientation", {}),
        "frames": frames,
        "weapons": weapons,
        "helmets": helmets,
        "questions": questions,
    }
    return payload, questions



# ---------------------------------------------------------------------------
# assembly - one body + helmet + item, driven only by anchor values
# ---------------------------------------------------------------------------

def aval(entry, default=None):
    """Read an anchor whether it is wrapped {value, ...} or already a plain value."""
    if entry is None:
        return default
    if isinstance(entry, dict) and "value" in entry:
        return entry["value"]
    return entry


def part_for(parts, frame, cls=("body", "corpse")):
    for tmp in sorted(parts):
        p = parts[tmp]
        if p["slot"] == frame and p["cls"] in cls:
            return tmp
    return None


def first_of(parts, cls):
    for tmp in sorted(parts):
        if parts[tmp]["cls"] == cls:
            return tmp
    return None


def ink_bounds(alpha):
    rows = np.nonzero(alpha.any(1))[0]
    cols = np.nonzero(alpha.any(0))[0]
    if not len(rows) or not len(cols):
        return None
    return int(rows.min()), int(rows.max()), int(cols.min()), int(cols.max())


def place_at(rgb, alpha, part, x, y):
    """Copy a part so its canvas origin lands at (x, y); refuse to clip."""
    h, w = alpha.shape
    if x < 0 or y < 0 or x + part["cw"] > w or y + part["ch"] > h:
        return False
    m = part["alpha"]
    sub_rgb = rgb[y:y + part["ch"], x:x + part["cw"]]
    sub_a = alpha[y:y + part["ch"], x:x + part["cw"]]
    sub_rgb[m] = part["qrgb"][m]
    sub_a |= m
    return True


def helmet_at(part, seat, bxo, byo, anchor=None):
    """Place a helmet so its anchor point lands on the seat reference.

    The seat reference is the head centre x and the row below the head box
    (rim row).  The helmet's anchor default is the rim centre (bottom ink row
    on the head centre x); asymmetric helmets (crest, visor, spikes) move this
    anchor in the approved file.  No search: the anchor is used exactly as
    approved, never silently shifted.
    """
    b = ink_bounds(part["alpha"])
    if b is None or seat is None:
        return None
    hi1, ci0, ci1 = b[1], b[2], b[3]
    if anchor is None:
        ax = (ci0 + ci1) / 2.0
        ay = float(hi1)
    else:
        ax, ay = float(anchor[0]), float(anchor[1])
    if len(seat) >= 4:
        cx = (float(seat[0]) + float(seat[2])) / 2.0
        cy = float(seat[3]) + 1.0
    else:
        # A point seat is the approved head centre itself: the helmet anchor
        # (jaw) must land exactly on it, so the helmet grows upward from the
        # neck instead of hanging off the bottom of a derived head box.
        cx, cy = float(seat[0]), float(seat[1])
    hx = int(round(bxo + cx - ax))
    hy = int(round(byo + cy - ay))
    return hx, hy


def orientation_of(run, anchors, tmp, frame):
    label = ((anchors.get("weapons") or {}).get(tmp) or {}).get("label")
    table = run.get("orientation") or {}
    for key in (label, tmp):
        if key and key in table:
            return int(table[key].get(frame, 0))
    return 0


def weapon_kind(anchors, tmp):
    return ((anchors.get("weapons") or {}).get(tmp) or {}).get("kind", "melee")


def assemble_frame(run, pal, parts, anchors, frame, helmet_tmp, item_tmp):
    """Body + helmet + item on the variant canvas; returns rgb, alpha, checks."""
    var_w, var_h = run["canvas"]["variant"]
    pad = int(run["canvas"].get("variant_pad", 10))
    checks = []
    rgb = np.zeros((var_h, var_w, 3), np.uint8)
    alpha = np.zeros((var_h, var_w), bool)
    bt = part_for(parts, frame)
    if bt is None:
        checks.append(("body part", frame, "FAIL", "no body part for this frame"))
        return rgb, alpha, checks
    bp = parts[bt]
    bx = run["canvas"].get("variant_body_x")
    if bx is None or bp["cw"] != run["canvas"]["body"][0]:
        bx = (var_w - bp["cw"]) // 2
    by = var_h - pad - bp["ch"]
    if not place_at(rgb, alpha, bp, bx, by):
        checks.append(("body inside canvas", f"({bx},{by})", "FAIL", ""))
        return rgb, alpha, checks
    fc = (anchors.get("frames") or {}).get(frame) or {}
    body_ink = ink_bounds(bp["alpha"])
    body_left = bx + body_ink[2]
    body_right = bx + body_ink[3]

    if helmet_tmp is not None:
        hp = parts[helmet_tmp]
        hb = ink_bounds(hp["alpha"])
        if bp["cls"] == "corpse":
            hx = body_left - 2 - (hb[3] + 1)
            hy = by + bp["ch"] - 1 - hb[1]
            if place_at(rgb, alpha, hp, hx, hy):
                ok = abs(hy + hb[1] - (by + bp["ch"] - 1)) <= 1 and \
                    hx + hb[3] < body_left
                checks.append(("helmet on the ground beside the head",
                               f"({hx},{hy})", "PASS" if ok else "FAIL",
                               "" if ok else "шлем не лежит на земле рядом"))
            else:
                checks.append(("helmet inside canvas", f"({hx},{hy})", "FAIL",
                               "шлем выходит за холст"))
        else:
            seat = aval(fc.get("helmet_seat")) or aval(fc.get("head"))
            ha = (anchors.get("helmets") or {}).get(helmet_tmp) or {}
            anchor = aval(ha.get("head"))
            pos = helmet_at(hp, seat, bx, by, anchor) if seat else None
            if pos is None:
                checks.append(("helmet anchor", frame, "FAIL",
                               "no helmet_seat/head anchor for this frame"))
            elif not place_at(rgb, alpha, hp, pos[0], pos[1]):
                checks.append(("helmet inside canvas", f"{pos}", "FAIL",
                               "the approved seat puts the helmet outside the "
                               "canvas; it is not shifted silently"))
            else:
                checks.append(("helmet inside canvas", f"{pos}", "PASS", ""))
                hx, hy = pos
                worn = np.zeros((var_h, var_w), bool)
                worn[hy:hy + hp["ch"], hx:hx + hp["cw"]] = hp["alpha"]
                hd = aval(fc.get("head"))
                if hd:
                    ry0, ry1 = int(round(hd[1])) + by, int(round(hd[3])) + by
                    rx0, rx1 = int(round(hd[0])) + bx, int(round(hd[2])) + bx
                    cov = sum(1 for yy in range(max(0, ry0), min(var_h, ry1 + 1))
                              if worn[yy, max(0, rx0):min(var_w, rx1 + 1)].any())
                    tot = max(1, min(var_h, ry1 + 1) - max(0, ry0))
                    frac = cov / tot
                    checks.append(("helmet covers the head",
                                   f"{100 * frac:.0f}% of {tot} rows",
                                   "PASS" if frac >= 0.6 else "WARN",
                                   "" if frac >= 0.6 else "шлем не закрывает голову"))
                rim = hy + hb[1]
                sup = [1 if rim + 1 < var_h and alpha[rim + 1, x] else 0
                       for x in range(max(0, hx), min(var_w, hx + hp["cw"]))
                       if hp["alpha"][hb[1], x - hx]]
                hole = run_len = 0
                for v in sup[1:-1]:
                    run_len = run_len + 1 if not v else 0
                    hole = max(hole, run_len)
                cont = sum(sup) / max(1, len(sup))
                ok = hole < 2 and cont >= 0.5
                checks.append(("helmet seam",
                               f"{100 * cont:.0f}% joined, {hole} px max hole",
                               "PASS" if ok else "WARN",
                               "" if ok else "разрыв по границе шлема"))

    if item_tmp is not None:
        ip = parts[item_tmp]
        ib = ink_bounds(ip["alpha"])
        kind = weapon_kind(anchors, item_tmp)
        if bp["cls"] == "corpse":
            if not run.get("corpse_item", True):
                checks.append(("item inside canvas", "none by design",
                               "PASS", "corpse carries no dropped item"))
            else:
                offy = by + bp["ch"] - 1 - ib[1]
                cand = [body_right + 2, body_left - 2 - ip["cw"]]
                offx = next((c for c in cand if 0 <= c <= var_w - ip["cw"]), None)
                if offx is None:
                    checks.append(("item inside canvas", "no room", "FAIL",
                                   "a dropped item does not fit beside the corpse"))
                else:
                    place_at(rgb, alpha, ip, offx, offy)
                    checks.append(("item inside canvas", f"({offx},{offy})",
                                   "PASS", ""))
        elif kind == "shield":
            centre = (aval(fc.get("shield_seat"))
                      or aval(fc.get("forearm_centre")))
            if not centre:
                checks.append(("shield anchor", frame, "FAIL",
                               "no forearm anchor for this frame"))
            else:
                offx = int(round(bx + centre[0] - (ip["cw"] - 1) / 2.0))
                offy = int(round(by + centre[1] - (ip["ch"] - 1) / 2.0))
                if place_at(rgb, alpha, ip, offx, offy):
                    checks.append(("item inside canvas", f"({offx},{offy})",
                                   "PASS", ""))
                    fa = aval(fc.get("forearm"))
                    if fa:
                        fx0, fy0 = int(np.floor(fa[0])), int(np.floor(fa[1]))
                        fx1, fy1 = int(np.ceil(fa[2])), int(np.ceil(fa[3]))
                        zone = np.zeros((var_h, var_w), bool)
                        zone[by + max(0, fy0):by + max(0, fy1) + 1,
                             bx + max(0, fx0):bx + max(0, fx1) + 1] = \
                            bp["alpha"][max(0, fy0):max(0, fy1) + 1,
                                        max(0, fx0):max(0, fx1) + 1]
                        sh = np.zeros((var_h, var_w), bool)
                        sh[offy:offy + ip["ch"], offx:offx + ip["cw"]] = \
                            ip["alpha"]
                        want, got = int(zone.sum()), int((zone & sh).sum())
                        frac = got / max(1, want)
                        checks.append(("shield covers the forearm",
                                       f"{100 * frac:.0f}% of {want} px",
                                       "PASS" if frac >= 0.9 else "WARN",
                                       "" if frac >= 0.9 else
                                       "щит не закрывает предплечье целиком"))
                else:
                    checks.append(("item inside canvas", f"({offx},{offy})",
                                   "FAIL", "the approved anchor puts the shield "
                                           "outside the canvas"))
        else:
            deg = orientation_of(run, anchors, item_tmp, frame)
            if deg % 90:
                checks.append(("item orientation", f"{deg} deg", "FAIL",
                               "rotation must be a multiple of 90"))
                deg = 0
            w = (anchors.get("weapons") or {}).get(item_tmp) or {}
            rot_rgb, rot_a, grip = rotate_item(ip, deg, aval(w.get("grip")))
            anchor = (aval(fc.get("item_anchor")) or aval(fc.get("palm"))
                      or aval(fc.get("fist")))
            if not anchor:
                checks.append(("item anchor", frame, "FAIL",
                               "no item anchor for this frame"))
            else:
                offx = int(round(bx + anchor[0] - grip[0]))
                offy = int(round(by + anchor[1] - grip[1]))
                rh, rw = rot_a.shape
                if offx < 0 or offy < 0 or offx + rw > var_w or offy + rh > var_h:
                    checks.append(("item inside canvas", f"({offx},{offy})",
                                   "FAIL", "the approved anchor puts the item "
                                           "outside the canvas; it is not "
                                           "shifted silently"))
                else:
                    sub = rgb[offy:offy + rh, offx:offx + rw]
                    sub[rot_a] = rot_rgb[rot_a]
                    alpha[offy:offy + rh, offx:offx + rw] |= rot_a
                    checks.append(("item inside canvas",
                                   f"({offx},{offy}) {rw}x{rh}", "PASS", ""))
                    dist = float(np.hypot(offx + grip[0] - (bx + anchor[0]),
                                          offy + grip[1] - (by + anchor[1])))
                    checks.append(("item on the hand", f"{dist:.1f} px",
                                   "PASS" if dist <= 1.5 else "WARN",
                                   "" if dist <= 1.5 else "предмет не на кулаке"))
                    hz = aval(fc.get("hand_zone"))
                    if hz:
                        zx0, zy0 = int(np.floor(hz[0])) + bx, int(np.floor(hz[1])) + by
                        zx1, zy1 = int(np.ceil(hz[2])) + bx, int(np.ceil(hz[3])) + by
                        zone = np.zeros((var_h, var_w), bool)
                        zone[max(0, zy0):max(0, zy1) + 1,
                             max(0, zx0):max(0, zx1) + 1] = True
                        item_mask = np.zeros((var_h, var_w), bool)
                        item_mask[offy:offy + rh, offx:offx + rw] = rot_a
                        overlap = int((zone & item_mask).sum())
                        attack = frame.startswith("attack")
                        ok = overlap > 0 or attack
                        checks.append(("grip zone overlaps the hand",
                                       f"{overlap} px", "PASS" if ok else "WARN",
                                       "" if ok else
                                       "предмет не перекрывает зону хвата"))

    refresh_outline(alpha, rgb, pal["outline"])
    ys, xs = np.nonzero(alpha)
    per = [(y, x) for y, x in zip(ys, xs)
           if not alpha[y - 1, x] or not alpha[y + 1, x]
           or not alpha[y, x - 1] or not alpha[y, x + 1]]
    out = tuple(int(v) for v in pal["outline"])
    share = sum(1 for y, x in per
                if tuple(int(v) for v in rgb[y, x]) == out) / max(1, len(per))
    checks.append(("contour is outline", f"{100 * share:.0f}% of {len(per)} px",
                   "PASS" if share >= 0.90 else "FAIL",
                   "" if share >= 0.90 else "внешний периметр не outline"))
    allowed = {tuple(int(v) for v in pal[k]) for k in ROLES}
    used = {tuple(int(v) for v in c) for c in rgb[alpha]}
    off = used - allowed
    checks.append(("no colour outside the palette", f"{len(used)} colours",
                   "PASS" if not off else "FAIL",
                   str(sorted(off)[:2]) if off else ""))
    return rgb, alpha, checks


# ---------------------------------------------------------------------------
# previews with magenta anchor crosses
# ---------------------------------------------------------------------------

def draw_cross(dr, x, y, k):
    """5x5 source-pixel cross in magenta, drawn over the pixels, not in palette."""
    cx = int(round((float(x) + 0.5) * k))
    cy = int(round((float(y) + 0.5) * k))
    arm = 2 * k
    thick = max(1, k // 2)
    dr.line([cx - arm, cy, cx + arm, cy], fill=CROSS_RGB, width=thick)
    dr.line([cx, cy - arm, cx, cy + arm], fill=CROSS_RGB, width=thick)


def frame_crosses(fc):
    """Cross targets from a frame anchor (works for both slim and full maps)."""
    pts = []
    for key in ("head", "helmet_seat"):
        v = aval(fc.get(key))
        if not v:
            continue
        pts.append(((v[0] + v[2]) / 2.0, (v[1] + v[3]) / 2.0)
                   if len(v) >= 4 else (v[0], v[1]))
    for key in ("fist", "palm", "item_anchor", "forearm_centre"):
        v = aval(fc.get(key))
        if v:
            pts.append((v[0], v[1]))
    paws = aval(fc.get("paws"))
    if paws:
        pts.extend((p[0], p[1]) for p in paws)
    mouth = aval(fc.get("mouth"))
    if mouth:
        pts.append((mouth[0], mouth[1]))
    return pts


def parts_sheet(path, parts, anchors, order, k=4):
    tiles = []
    for tmp in order:
        p = parts[tmp]
        img = zoom(p["qrgb"], p["alpha"], k, cell=16)
        dr = ImageDraw.Draw(img)
        pts = []
        if p["cls"] in ("body", "corpse"):
            pts = frame_crosses((anchors.get("frames") or {}).get(p["slot"]) or {})
        elif p["cls"] == "helmet":
            h = (anchors.get("helmets") or {}).get(tmp) or {}
            v = aval(h.get("head"))
            if v:
                pts.append((v[0], v[1]))
        else:
            w = (anchors.get("weapons") or {}).get(tmp) or {}
            for key in ("grip", "fore"):
                v = aval(w.get(key))
                if v:
                    pts.append((v[0], v[1]))
        for x, y in pts:
            draw_cross(dr, x, y, k)
        dr.text((3, 2), tmp, fill=(255, 235, 120))
        tiles.append(img)
    cols = 5
    tw = max(t.width for t in tiles) + 12
    th = max(t.height for t in tiles) + 22
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (tw * cols, th * rows), (24, 24, 30))
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        sheet.paste(t, (c * tw + 6, r * th + 18))
    sheet.save(path)




def assembly_sheet(path, run, parts, anchors, frames, images, k=8):
    """Frame grid x8 on a checkerboard, with the anchors crossed in magenta."""
    var_w, var_h = run["canvas"]["variant"]
    tw, th = var_w * k + 12, var_h * k + 28
    grid = Image.new("RGB", (tw * max(1, len(frames)), th), (22, 22, 28))
    dr_grid = ImageDraw.Draw(grid)
    for c, frame in enumerate(frames):
        rgb, alpha = images[frame]
        img = zoom(rgb, alpha, k, cell=16)
        dr = ImageDraw.Draw(img)
        bt = part_for(parts, frame)
        bp = parts[bt] if bt else None
        bx = run["canvas"].get("variant_body_x")
        if bp is not None and (bx is None
                               or bp["cw"] != run["canvas"]["body"][0]):
            bx = (var_w - bp["cw"]) // 2
        by = var_h - int(run["canvas"].get("variant_pad", 10)) - \
            (bp["ch"] if bp else 0)
        fc = (anchors.get("frames") or {}).get(frame) or {}
        for x, y in frame_crosses(fc):
            draw_cross(dr, (bx or 0) + x, by + y, k)
        grid.paste(img, (c * tw + 6, 20))
        dr_grid.text((c * tw + 6, 4), frame, fill=(255, 235, 120))
    grid.save(path)


# ---------------------------------------------------------------------------
# GIF previews
# ---------------------------------------------------------------------------

def indexed_frame(rgb, alpha, pal, scale):
    big_rgb = np.repeat(np.repeat(rgb, scale, 0), scale, 1)
    big_a = np.repeat(np.repeat(alpha, scale, 0), scale, 1)
    idx = np.full(big_a.shape, 255, np.uint8)
    for i, key in enumerate(ROLES):
        c = pal[key]
        m = (big_a & (big_rgb[..., 0] == c[0]) & (big_rgb[..., 1] == c[1])
             & (big_rgb[..., 2] == c[2]))
        idx[m] = i
    im = Image.fromarray(idx, "P")
    table = []
    for key in ROLES:
        table.extend(int(v) for v in pal[key])
    table.extend([0] * (768 - len(table)))
    im.putpalette(table)
    return im


def save_gif(path, frames, durations, pal, scale):
    if not frames:
        return False
    imgs = [indexed_frame(rgb, alpha, pal, scale) for rgb, alpha in frames]
    imgs[0].save(path, save_all=True, append_images=imgs[1:],
                 duration=durations, loop=0, transparency=255,
                 disposal=2, optimize=False)
    return True


def body_origin(run, bp):
    var_w, var_h = run["canvas"]["variant"]
    bx = run["canvas"].get("variant_body_x")
    if bx is None or bp["cw"] != run["canvas"]["body"][0]:
        bx = (var_w - bp["cw"]) // 2
    by = var_h - int(run["canvas"].get("variant_pad", 10)) - bp["ch"]
    return bx, by


def grip_in_body(anchors, run, parts, frame):
    """Item grip expressed in body-local coordinates (body origin subtracted)."""
    fc = (anchors.get("frames") or {}).get(frame) or {}
    bt = part_for(parts, frame)
    if bt is None:
        return None
    a = (aval(fc.get("item_anchor")) or aval(fc.get("palm"))
         or aval(fc.get("fist")))
    if a is None:
        return None
    bx, by = body_origin(run, parts[bt])
    return float(a[0]) - bx, float(a[1]) - by


def rotated_shape(part, deg):
    if deg % 90:
        deg = 0
    k = (-(deg // 90)) % 4
    a = np.rot90(part["alpha"], k)
    b = ink_bounds(a)
    return b[3] - b[2] + 1, b[1] - b[0] + 1


# ---------------------------------------------------------------------------
# report printing
# ---------------------------------------------------------------------------

def print_summary(rep, title):
    c = counts(rep)
    print("\n" + "=" * 78)
    print(f"REPORT  {title}")
    print("=" * 78)
    print("verdicts    :", "  ".join(f"{k}={v}" for k, v in c.items()))
    for v in ("FAIL", "WARN", "TODO"):
        rows = [r for r in rep if r["verdict"] == v]
        if not rows:
            continue
        print(f"\n{v} ({len(rows)})")
        seen = set()
        for r in rows:
            key = (r["stage"], r["check"], r["note"])
            if key in seen:
                continue
            seen.add(key)
            objs = sorted({x["object"] for x in rows
                           if (x["stage"], x["check"], x["note"]) == key})
            who = objs[0] if len(objs) == 1 else f"{objs[0]} .. {objs[-1]}"
            tail = f"   <- {r['note']}" if r["note"] else ""
            print(f"  [{r['stage']}] {who}: {r['check']} = {r['value']}{tail}")


def write_report(path, rep):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=REPORT_FIELDS)
        wr.writeheader()
        wr.writerows(rep)


# ---------------------------------------------------------------------------
# phase A - stages 0-6
# ---------------------------------------------------------------------------

def proposal_status(path, orig_path):
    """(exists, edited) for a proposal file."""
    if not path.is_file():
        return False, False
    if not orig_path.is_file():
        return True, False
    return True, read_json(path) != read_json(orig_path)


def write_proposal(path, orig_path, payload, rep, label):
    """Never clobber a human edit: a differing proposal is left in place."""
    exists, edited = proposal_status(path, orig_path)
    if exists and edited:
        note(rep, "phase_a", label, "kept the edited proposal", path.name,
             "WARN", "the file differs from the generated baseline, so it is "
                     "not overwritten; the fresh derivation is in "
                     f"{path.stem}.new.json")
        write_json(path.with_name(path.stem + ".new.json"), payload)
        return
    write_json(path, payload)
    write_json(orig_path, payload)


def reset_dir(path):
    """Create an empty directory at path, tolerating a stuck read-only dir entry
    (drvfs/9p) where rmtree fails to unlink the directory itself.  Falls back to
    clearing contents in place so analyze can still precede."""
    try:
        if path.exists():
            shutil.rmtree(path)
    except OSError:
        # Directory entry itself cannot be removed; clear its contents instead.
        if path.is_dir():
            for child in path.iterdir():
                if child.is_dir():
                    reset_dir(child)
                else:
                    child.unlink()
    path.mkdir(parents=True, exist_ok=True)


def analyze(root, sheet_arg, race, role):
    run = load_run(root, race, role, sheet_arg)
    sheet = sheet_path_for(root, run)
    out = work_dir(root, race, role)
    pa = out / "phase_a"
    prev = pa / "preview"
    prev.mkdir(parents=True, exist_ok=True)
    pdir = pa / "parts"
    reset_dir(pdir)
    rep = []

    print("=" * 78)
    print(f"PHASE A  {race}/{role}   sheet {sheet.name}")
    print("=" * 78)

    # ---- stage 0 -----------------------------------------------------------
    seg = segment_sheet(sheet, int(run["min_area"]))
    print(f"background : rgb{tuple(int(v) for v in seg['bg'])}  "
          f"lum {seg['bg_lum']:.1f}")
    print(f"objects    : {len(seg['objs'])} with area >= {int(run['min_area'])}")
    note(rep, "segment", "sheet", "objects", len(seg["objs"]), "PASS")

    # ---- stage 1 -----------------------------------------------------------
    lum_full = luminance(seg["med"])
    if run.get("hand_edited"):
        note(rep, "shadow", "sheet", "stage skipped", "hand_edited: true",
             "PASS", "the sheet was edited by hand; no cast shadow is expected")
        print("shadow     : skipped (hand_edited)")
    else:
        for o in seg["objs"]:
            clean, rows = strip_shadow(rep, o["mask"], lum_full, seg["bg_lum"],
                                       f"({o['x0']},{o['y0']})", True)
            o["mask"] = clean
            x0, y0, x1, y1 = bbox(clean)
            o.update(x0=x0, y0=y0, x1=x1, y1=y1, w=x1 - x0 + 1, h=y1 - y0 + 1)
            if rows:
                print(f"  shadow {o['w']}x{o['h']} at ({x0},{y0}): rows "
                      f"{rows[0]['y']}-{rows[-1]['y']} cut")

    # ---- stage 0b / 0c -----------------------------------------------------
    seg["objs"] = merge_near(rep, seg["objs"])
    asg = bind(rep, run, seg)
    segmentation_preview(seg, asg, prev / "segmentation.png", run)
    print(f"bound      : {sorted(asg)}")
    for frame in run["frames"]:
        if frame not in asg:
            note(rep, "segment", frame, "expected frame", "absent from sheet",
                 "TODO", "run.yaml lists this frame but the sheet has no object "
                         "for it; nothing is invented")

    # ---- stage 2 -----------------------------------------------------------
    parts = downscale_parts(rep, run, seg, asg)
    for frame in run["frames"]:
        if part_for(parts, frame) is None:
            note(rep, "scale", frame, "body part", "missing", "FAIL",
                 "a frame in run.yaml produced no body part")
    for tmp, p in parts.items():
        if p["cls"] == "item":
            expect = max(1.0, p["src_px"] * p["scale"] ** 2)
            retain = p["dst_px"] / expect
            note(rep, "weapon", p["slot"], "kept its shape after downscale",
                 f"{100 * retain:.0f}% of ~{expect:.0f} px",
                 "PASS" if retain >= 0.60 else "FAIL",
                 "" if retain >= 0.60 else "предмет схлопнулся в линию")

    # ---- stage 3 -----------------------------------------------------------
    hues = tuple(run.get("accent_hues") or [330, 15])
    pal, clusters = build_role_palette(rep, parts, hues)
    recolor_offhue(rep, parts, pal, hues)
    pa_arr = pal_arr(pal)
    for p in parts.values():
        p["qrgb"] = quantise(p["rgb"], p["alpha"], pa_arr)
    distinct = len({tuple(int(v) for v in pal[k]) for k in ROLES})
    note(rep, "palette", "role", "5 distinct colours", distinct,
         "PASS" if distinct == 5 else "FAIL")
    src_l, map_l, bs, bm = [], [], [], []
    for p in parts.values():
        a = p["alpha"]
        if not a.any():
            continue
        src_l.append(float(luminance(p["rgb"][a]).mean()))
        map_l.append(float(luminance(p["qrgb"][a]).mean()))
        l = luminance(p["rgb"][a])
        sel = l >= np.percentile(l, 95)
        if sel.any():
            bs.extend(l[sel].tolist())
            bm.extend(luminance(p["qrgb"][a][sel]).tolist())
    ratio = float(np.mean(map_l) / max(1e-6, np.mean(src_l)))
    keep = float(np.mean(bm) / max(1e-6, np.mean(bs))) if bs else 1.0
    note(rep, "palette", "role", "darkening control", f"{100 * ratio:.1f}%",
         "PASS" if ratio >= DARKEN_LIMIT else "FAIL",
         "" if ratio >= DARKEN_LIMIT else "палитра затемнена")
    note(rep, "palette", "role", "light zone kept", f"{100 * keep:.1f}%",
         "PASS" if keep >= LIGHT_LIMIT else "FAIL",
         "" if keep >= LIGHT_LIMIT else "светлая зона потеряна")
    print("palette    : " + "  ".join(
        f"{k}=#{''.join('%02x' % int(v) for v in pal[k])}" for k in ROLES))
    print(f"luminance  : {np.mean(src_l):.1f} -> {np.mean(map_l):.1f} "
          f"({100 * ratio:.1f}%), bright zone kept {100 * keep:.1f}%")

    sw = Image.new("RGB", (5 * 66 + 4, 82), "white")
    dr = ImageDraw.Draw(sw)
    for i, key in enumerate(ROLES):
        x = 2 + i * 66
        dr.rectangle([x, 2, x + 62, 56], fill=tuple(int(v) for v in pal[key]))
        dr.text((x + 2, 58), key, fill="black")
        dr.text((x + 2, 70), "#%02x%02x%02x" % tuple(int(v) for v in pal[key]),
                fill="black")
    sw.save(out / "palette_swatch.png")
    write_json(out / "palette.json", {
        "race": race, "role": role, "source": sheet.name,
        "roles": {k: [int(v) for v in pal[k]] for k in ROLES},
        "hex": {k: "#%02x%02x%02x" % tuple(int(v) for v in pal[k])
                for k in ROLES},
        "metric": "sqrt(2*dR^2 + 4*dG^2 + 3*dB^2)",
        "clusters": [{"rgb": [int(round(v)) for v in c], "weight": int(round(w))}
                     for c, w in sorted(clusters, key=lambda c: -c[1])],
    })

    # ---- stage 4 -----------------------------------------------------------
    order, mapping = assign_temp_names(run, parts)
    by_tmp = {tmp: parts[mapping[tmp]] for tmp in order}
    save_temp_parts(out, by_tmp, order)
    entries, parts_payload = build_parts_proposal(rep, run, out, by_tmp,
                                                 order, pal)
    write_json(pa / "part_stats.json", {
        tmp: {"src_px": int(by_tmp[tmp]["src_px"]),
              "dst_px": int(by_tmp[tmp]["dst_px"]),
              "scale": round(float(by_tmp[tmp]["scale"]), 6),
              "size": [int(by_tmp[tmp]["cw"]), int(by_tmp[tmp]["ch"])]}
        for tmp in order})

    # ---- stage 5 -----------------------------------------------------------
    # Stage 5 proposes anchors; stage 4 knows the parts, so we can render the
    # assembly checks with the full geometry while the on-disk proposal stays
    # slim (only the human-editable coordinates: head centre, item anchor,
    # weapon grip and fore).  The full maps are rebuilt on read by
    # derive_anchors, so the file is the single source of truth for the anchor
    # *values* and the part pixels are the source of truth for the geometry.
    full_anchors, questions = write_anchors_proposal(run, out, by_tmp, order,
                                                     sheet.name)
    anchors = slim_anchors(full_anchors)
    anchors_full = derive_anchors(run, by_tmp, None, anchors)
    write_proposal(out / "anchors_proposal.json",
                   out / "anchors_proposal.orig.json", anchors, rep, "anchors")
    write_proposal(out / "parts_proposal.json",
                   out / "parts_proposal.orig.json", parts_payload, rep, "parts")

    # ---- stage 6 -----------------------------------------------------------
    helmet_tmp = first_of(by_tmp, "helmet")
    item_tmp = first_of(by_tmp, "item")
    test_frames = [f for f in run["frames"] if part_for(by_tmp, f)]
    images = {}
    for frame in test_frames:
        rgb, alpha, checks = assemble_frame(run, pal, by_tmp, anchors_full,
                                            frame, helmet_tmp, item_tmp)
        images[frame] = (rgb, alpha)
        for check, value, verdict, text in checks:
            note(rep, "assembly", frame, check, value, verdict, text)
        im = np.zeros((alpha.shape[0], alpha.shape[1], 4), np.uint8)
        im[..., :3] = rgb
        im[..., 3] = np.where(alpha, 255, 0).astype(np.uint8)
        Image.fromarray(im, "RGBA").save(pa / f"test_{frame}.png")
    parts_sheet(out / "anchor_preview.png", by_tmp, anchors, order)
    assembly_sheet(out / "test_assembly.png", run, by_tmp, anchors, test_frames,
                   images)

    # ---- stop --------------------------------------------------------------
    write_report(pa / "report_phase_a.csv", rep)
    print_summary(rep, f"PHASE A {race}/{role}")
    print("\n" + "=" * 78)
    print("APPROVAL PACKAGE  (nothing below runs until you say so)")
    print("=" * 78)
    print(f"  anchors_proposal.json  {len(anchors['frames'])} frames, "
          f"{len(anchors['weapons'])} weapons")
    print(f"  parts_proposal.json    {len(entries)} parts")
    print("  anchor_preview.png     magenta crosses on every part")
    print("  test_assembly.png      body idle + helmet_1 + item_1, all frames x8")
    print("  phase_a/preview/segmentation.png")
    if questions:
        print(f"\nquestions ({len(questions)})")
        for q in questions:
            print(f"  - {q['about']}: {q['why']}")
            for opt in q["options"]:
                print(f"      * {opt}")
    print("\nSTOP. Edit anchors_proposal.json / parts_proposal.json (the edits")
    print("are the truth), rename them to anchors.json / parts.json, then run:")
    print(f"  python3 sprite_pipeline.py finalize {race} {role}")
    return 0 if counts(rep)["FAIL"] == 0 else 1


# ---------------------------------------------------------------------------
# phase B - stages 7-10
# ---------------------------------------------------------------------------

def flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    else:
        out[prefix] = obj
    return out


def anchors_diff(orig, approved):
    a, b = flatten(orig), flatten(approved)
    keys = sorted(set(a) | set(b))
    changes = []
    for k in keys:
        if a.get(k, "<absent>") != b.get(k, "<absent>"):
            changes.append({"key": k, "proposal": a.get(k, "<absent>"),
                            "approved": b.get(k, "<absent>")})
    return changes


def read_palette(out):
    j = read_json(out / "palette.json")
    return {k: np.array(j["roles"][k], np.uint8) for k in ROLES}


def load_approved_parts(rep, out, pa, anchors):
    doc = read_json(out / "parts.json")
    entries = doc.get("parts") if isinstance(doc, dict) else doc
    if not isinstance(entries, list):
        raise SystemExit(f"{out / 'parts.json'}: expected a `parts` list")
    parts, order, tid_of = {}, [], {}
    for e in entries:
        tid = e.get("temp_id")
        name = e.get("name") or e.get("slot")
        cls = e.get("class")
        slot = e.get("slot")
        if not tid or not name or not cls or not slot:
            note(rep, "finalize", e.get("temp_id", "?"), "parts.json entry",
                 "incomplete", "FAIL", "an entry needs temp_id, name, class, slot")
            continue
        if not safe_name(name):
            note(rep, "finalize", tid, "part name", name, "FAIL",
                 "a file name may only use letters, digits, _ and -")
            continue
        src = pa / "parts" / f"{tid}.png"
        if not src.is_file():
            note(rep, "finalize", tid, "phase A part", "missing", "FAIL",
                 f"{src} is not there; re-run analyze")
            continue
        im = np.asarray(Image.open(src).convert("RGBA"))
        alpha = im[..., 3] > 0
        rgb = im[..., :3].copy()
        p = dict(slot=slot, cls=cls, rgb=rgb, qrgb=rgb, alpha=alpha,
                 cw=im.shape[1], ch=im.shape[0])
        if cls == "item":
            w = ((anchors.get("weapons") or {}).get(tid)
                 or (anchors.get("weapons") or {}).get(name))
            grip = aval(w.get("grip")) if w else None
            if grip is None:
                note(rep, "finalize", tid, "weapon grip anchor", "missing",
                     "FAIL", "an item cannot be held without a grip anchor")
            else:
                p["grip"] = (float(grip[0]), float(grip[1]))
        parts[name] = p
        order.append(name)
        tid_of[name] = tid
    return parts, order, tid_of


def normalise_weapons(anchors, parts, tid_of):
    out = {}
    for name, p in parts.items():
        if p["cls"] != "item":
            continue
        w = ((anchors.get("weapons") or {}).get(tid_of.get(name))
             or (anchors.get("weapons") or {}).get(name))
        if w:
            out[name] = w
    a = dict(anchors)
    a["weapons"] = out
    helms = {}
    for name, p in parts.items():
        if p["cls"] != "helmet":
            continue
        h = ((anchors.get("helmets") or {}).get(tid_of.get(name))
             or (anchors.get("helmets") or {}).get(name))
        if h:
            helms[name] = h
    a["helmets"] = helms
    return a


def check_part_palette(rep, name, p, pal, stage="finalize"):
    allowed = {tuple(int(v) for v in pal[k]) for k in ROLES}
    used = {tuple(int(v) for v in c) for c in p["qrgb"][p["alpha"]]}
    off = used - allowed
    note(rep, stage, name, "off-palette colours", len(off),
         "PASS" if not off else "FAIL", str(sorted(off)[:2]) if off else "")
    return not off


def save_variant(out, vi, frame, rgb, alpha):
    im = np.zeros((alpha.shape[0], alpha.shape[1], 4), np.uint8)
    im[..., :3] = rgb
    im[..., 3] = np.where(alpha, 255, 0).astype(np.uint8)
    path = out / f"variant_{vi}_{frame}.png"
    Image.fromarray(im, "RGBA").save(path)
    return path


def check_saved(path, pal, rep, obj):
    a = np.asarray(Image.open(path).convert("RGBA"))
    m = a[..., 3] > 0
    used = {tuple(int(v) for v in c) for c in a[m][..., :3]}
    allowed = {tuple(int(v) for v in pal[k]) for k in ROLES}
    off = used - allowed
    note(rep, "audit", obj, "on-disk palette", f"{len(used)} colours",
         "PASS" if not off else "FAIL", str(sorted(off)[:2]) if off else "")
    if not np.all((a[..., 3] == 0) | (a[..., 3] == 255)):
        note(rep, "audit", obj, "binary alpha", "partial", "FAIL",
             "anti-aliasing is forbidden")
    return a


def barrel_min(path):
    a = np.asarray(Image.open(path).convert("RGBA"))
    m = a[..., 3] > 0
    ys, xs = np.nonzero(m)
    if not len(xs):
        return 0
    x0, x1 = int(xs.min()), int(xs.max())
    worst = 99
    for x in range(x0 + (x1 - x0) // 2, x1 + 1):
        col = np.nonzero(m[:, x])[0]
        if not len(col):
            continue
        run = best = 1
        for i in range(1, len(col)):
            run = run + 1 if col[i] == col[i - 1] + 1 else 1
            best = max(best, run)
        worst = min(worst, best)
    return 0 if worst == 99 else worst


def finalize(root, race, role):
    run = load_run(root, race, role)
    out = work_dir(root, race, role)
    pa = out / "phase_a"
    rep = []
    print("=" * 78)
    print(f"PHASE B  {race}/{role}")
    print("=" * 78)
    missing = [n for n in ("anchors.json", "parts.json") if not (out / n).is_file()]
    if missing:
        raise SystemExit(
            f"phase B needs the approved files {missing} in {out}.\n"
            f"Phase A writes anchors_proposal.json / parts_proposal.json; a "
            f"human edits and renames them.  Phase B never approves by itself.")
    if not (pa / "parts").is_dir() or not (pa / "part_stats.json").is_file():
        raise SystemExit(f"phase A artifacts are missing in {pa}; run "
                         f"`python3 sprite_pipeline.py analyze <sheet> {race} "
                         f"{role}` again")

    anchors = read_json(out / "anchors.json")
    pal = read_palette(out)
    stats = read_json(pa / "part_stats.json")

    # ---- stage 7: finalise the parts --------------------------------------
    parts, order, tid_of = load_approved_parts(rep, out, pa, anchors)
    # The approved file is slim (head centre + item anchor + weapon grip/fore);
    # the assembly geometry is derived back from the parts on read.
    anchors_b = normalise_weapons(derive_anchors(run, parts, tid_of, anchors),
                                  parts, tid_of)
    pdir = out / "parts"
    if pdir.exists():
        shutil.rmtree(pdir)
    pdir.mkdir(parents=True)
    for name in order:
        p = parts[name]
        im = np.zeros((p["ch"], p["cw"], 4), np.uint8)
        im[..., :3] = p["qrgb"]
        im[..., 3] = np.where(p["alpha"], 255, 0).astype(np.uint8)
        Image.fromarray(im, "RGBA").save(pdir / f"{name}.png")
        check_part_palette(rep, name, p, pal)
        # The silhouette of a body/corpse/helmet must be hole-free even after
        # a human hand-edit.  Enclosed transparency here means a user punched a
        # hole through the shape, so it fails the build instead of silently
        # leaving a speck.  Item openings are intentional and stay a WARN.
        holes = closed_holes(p["alpha"])
        if holes and p["cls"] in ("body", "corpse", "helmet"):
            note(rep, "finalize", name, "silhouette holes",
                 f"{sum(int(h.sum()) for h in holes)} px", "FAIL",
                 "a hole was still enclosed by ink; hand edits must not hollow "
                 "the shape")
        elif holes:
            note(rep, "finalize", name, "silhouette holes",
                 f"{sum(int(h.sum()) for h in holes)} px", "WARN",
                 "kept: an item may have an intentional opening")
    note(rep, "finalize", "parts", "renamed from the proposal", len(order),
         "PASS")

    frames_anchor = anchors.get("frames") or {}
    for frame in run["frames"]:
        if frame not in frames_anchor:
            note(rep, "finalize", frame, "anchor present", "missing", "FAIL",
                 "якорь не применяется: anchors.json has no entry for this frame")
        if part_for(parts, frame) is None:
            note(rep, "finalize", frame, "body part", "missing", "FAIL",
                 "parts.json has no part for this frame")
    extra = sorted(set(frames_anchor) - set(run["frames"]))
    if extra:
        note(rep, "finalize", "anchors", "frames outside run.yaml", extra,
             "WARN", "an approved frame that no run.yaml frame plays is unused")

    orig_path = out / "anchors_proposal.orig.json"
    orig = read_json(orig_path) if orig_path.is_file() else {}
    changes = anchors_diff(orig, anchors)
    write_json(out / "anchors_log.json", {
        "race": race, "role": role, "changes": changes,
        "count": len(changes),
        "note": "proposal -> approved; the approved file is the only truth",
    })
    note(rep, "finalize", "anchors", "human edits recorded", len(changes),
         "PASS")

    # ---- stage 8: every frame x every combo -------------------------------
    combos = run.get("combos") or [[0, 0]]
    helmets = [n for n in order if parts[n]["cls"] == "helmet"]
    items = [n for n in order if parts[n]["cls"] == "item"]
    var_images = {}
    for vi, combo in enumerate(combos, 1):
        hi, ii = (list(combo) + [0, 0])[:2]
        hname = helmets[hi - 1] if hi else None
        iname = items[ii - 1] if ii else None
        if hi and not hname:
            note(rep, "assembly", f"combo {vi}", "helmet index", hi, "FAIL",
                 "the combo names a helmet that parts.json does not have")
        if ii and not iname:
            note(rep, "assembly", f"combo {vi}", "item index", ii, "FAIL",
                 "the combo names an item that parts.json does not have")
        for frame in run["frames"]:
            rgb, alpha, checks = assemble_frame(run, pal, parts, anchors_b,
                                                frame, hname, iname)
            var_images[(vi, frame)] = (rgb, alpha)
            tag = f"v{vi}_{frame}"
            for check, value, verdict, text in checks:
                note(rep, "assembly", tag, check, value, verdict, text)
            path = save_variant(out, vi, frame, rgb, alpha)
            check_saved(path, pal, rep, tag)

    # ---- stage 9: GIF previews --------------------------------------------
    ms = int(run.get("frame_ms", 120))
    if run.get("role") == "runner" or run.get("equipment") == "none":
        ms = int(run.get("runner_frame_ms", 90))
    scale = int(run.get("gif_scale", 4))
    for vi, combo in enumerate(combos, 1):
        hi, ii = (list(combo) + [0, 0])[:2]
        seq = [f for f in ("run_1", "run_2") if (vi, f) in var_images]
        if len(seq) == 2:
            save_gif(out / f"run_preview_{vi}.gif",
                     [var_images[(vi, f)] for f in seq], [ms, ms], pal, scale)
            g1 = grip_in_body(anchors_b, run, parts, "run_1")
            g2 = grip_in_body(anchors_b, run, parts, "run_2")
            if g1 and g2:
                drift = float(np.hypot(g1[0] - g2[0], g1[1] - g2[1]))
                note(rep, "gif", f"combo {vi}", "anchor floats",
                     f"{drift:.1f} px", "PASS" if drift <= 1.0 else "WARN",
                     "" if drift <= 1.0 else "якорь плавает между run_1 и run_2")
        else:
            note(rep, "gif", f"combo {vi}", "run preview", "no run pair",
                 "TODO", "the sheet has no run_1/run_2 pair; no GIF is invented")
        if iname and parts[iname]["cls"] == "item" \
                and weapon_kind(anchors_b, iname) == "melee":
            deg = orientation_of(run, anchors_b, iname, "run_2")
            w, h = rotated_shape(parts[iname], deg)
            ok = w < h
            note(rep, "gif", f"combo {vi}", "melee run_2 not horizontal",
                 f"{w}x{h} at {deg} deg", "PASS" if ok else "FAIL",
                 "" if ok else "orientation run_2 неверна")
        seq = [f for f in ("idle", "run_1", "run_2", "idle")
               if (vi, f) in var_images]
        if len(seq) == 4:
            save_gif(out / f"cycling_preview_{vi}.gif",
                     [var_images[(vi, f)] for f in seq],
                     [480, 120, 120, 240], pal, scale)

    # ---- stage 10: validation ---------------------------------------------
    for name in order:
        p = parts[name]
        st = stats.get(tid_of.get(name, ""), {})
        if p["cls"] == "item" and st:
            expect = max(1.0, st["src_px"] * st["scale"] ** 2)
            retain = st["dst_px"] / expect
            note(rep, "validate", name, "pixels kept", f"{100 * retain:.0f}%",
                 "PASS" if retain >= 0.60 else "FAIL",
                 "" if retain >= 0.60 else "предмет потерял больше 40% пикселей")
            role_of = next((e.get("role_of_part") for e in
                            (read_json(out / "parts.json").get("parts") or [])
                            if e.get("temp_id") == tid_of.get(name)), None)
            if role_of == "weapon_ranged":
                mn = barrel_min(pdir / f"{name}.png")
                note(rep, "validate", name, "barrel thickness", f"min {mn} px",
                     "PASS" if mn >= 2 else "WARN",
                     "" if mn >= 2 else "ствол тоньше 2 px читается как провод")
        if p["cls"] == "corpse":
            b = ink_bounds(p["alpha"])
            w, h = b[3] - b[2] + 1, b[1] - b[0] + 1
            note(rep, "validate", name, "corpse wider than tall", f"{w}x{h}",
                 "PASS" if w > h else "FAIL")
        if p["cls"] == "body":
            want = tuple(run["canvas"]["body"])
            note(rep, "validate", name, "body canvas",
                 f"{p['cw']}x{p['ch']}", "PASS"
                 if (p["cw"], p["ch"]) == want else "FAIL",
                 f"run.yaml asks {want[0]}x{want[1]}")

    files = sorted(pdir.glob("*.png")) + sorted(out.glob("variant_*.png"))
    union, bad = set(), []
    for f in files:
        a = np.asarray(Image.open(f).convert("RGBA"))
        m = a[..., 3] > 0
        used = {tuple(int(v) for v in c) for c in a[m][..., :3]}
        union |= used
        allowed = {tuple(int(v) for v in pal[k]) for k in ROLES}
        if used - allowed:
            bad.append(f.name)
    note(rep, "validate", "role", "one 5-colour palette in every file",
         f"{len(union)} colours / {len(files)} files",
         "PASS" if len(union) == 5 and not bad else "FAIL", ",".join(bad[:4]))

    write_report(out / "report.csv", rep)
    print_summary(rep, f"PHASE B {race}/{role}")
    print(f"\nanchors_log : {len(changes)} edit(s)")
    for ch in changes[:12]:
        print(f"  {ch['key']}: {ch['proposal']} -> {ch['approved']}")
    if len(changes) > 12:
        print(f"  ... {len(changes) - 12} more in anchors_log.json")
    print(f"\noutput      : {out.relative_to(root)}  ({len(order)} parts, "
          f"{len(combos) * len(run['frames'])} variants, "
          f"{len(list(out.glob('*.gif')))} gif)")
    return 0 if counts(rep)["FAIL"] == 0 else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="sprite_pipeline.py",
        description="Two-phase sheet pipeline: analyze (stop) then finalize.")
    ap.add_argument("--root", default=str(ROOT), help="repository root")
    sub = ap.add_subparsers(dest="cmd", required=True)
    an = sub.add_parser("analyze", help="phase A: stages 0-6, then stop")
    an.add_argument("sheet", help="sheet file name or path")
    an.add_argument("race")
    an.add_argument("role")
    fi = sub.add_parser("finalize", help="phase B: stages 7-10, approved input")
    fi.add_argument("race")
    fi.add_argument("role")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if args.cmd == "analyze":
        return analyze(root, args.sheet, args.race, args.role)
    return finalize(root, args.race, args.role)


if __name__ == "__main__":
    raise SystemExit(main())


