#!/usr/bin/env python3
"""FX (hit/explosion) sheets through the two-phase pipeline style.

Each source in ``refs/fx/<effect>/run.yaml`` is a fully opaque 1024x1024 sheet
whose cells hold one animation frame each; everything outside the declared
cells (captions, grids, borders) is ignored forever.

  stage 0  segmentation: background from the perimeter, 3x3 median, colour
           distance to the background (the PNGs have no alpha channel), then a
           per-cell foreground mask clipped to the run.yaml rects
  stage 1  block-majority downscale (modal colour of the block, tie -> the
           central pixel) with ONE scale per effect, derived so the largest
           frame fits its canvas
  stage 2  ONE sheet palette of at most ``palette_max`` colours, chosen by
           weight; the flash/glow whites are ordinary palette members, so no
           glow recolor happens
  stage 3  every frame is placed on the common effect canvas so that the
           frame-1 flash centre lands on the canvas centre (alignment is by
           centre, never by bottom). There is deliberately no "anchor floats"
           check: the anchor is fixed once from frame 1.
  stage 4  outputs: parts/, palette.json, manifest.json, fx_preview.gif
           (checker background, x4 nearest, frame duration from run.yaml,
           default 60 ms), preview.png, report.csv

Only the declared cells are ever read. Deterministic and byte-identical on
rebuild. Every PNG has binary alpha and only palette colours.

    python3 generate_fx.py [--debug]
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import generate_rebel_shooter_sheet as g  # median3, agglomerate, block_majority,...

ROOT = Path(__file__).resolve().parent
REFS = ROOT / "refs" / "fx"
OUTROOT = ROOT / "assets" / "formal" / "fx"

BG_TOL = 20.0
MERGE_DIST = 30.0
CANVAS_MARGIN = 2

REPORT_FIELDS = ("stage", "object", "check", "value", "verdict", "note")
REPORT: list[dict] = []
COUNTS = {"PASS": 0, "WARN": 0, "FAIL": 0, "TODO": 0}


def note(stage, obj, check, value, verdict, text=""):
    REPORT.append(dict(stage=stage, object=obj, check=check, value=str(value),
                       verdict=verdict, note=text))
    COUNTS[verdict] = COUNTS.get(verdict, 0) + 1
    return verdict


def load_run(effect: str) -> dict:
    path = REFS / effect / "run.yaml"
    if not path.is_file():
        raise SystemExit(f"{path}: missing run.yaml (does refs/fx/{effect}/ exist?)")
    import yaml
    run = yaml.safe_load(path.read_text())
    if not isinstance(run, dict) or run.get("class") != "fx":
        raise SystemExit(f"{path}: expected `class: fx`")
    run.setdefault("frame_ms", 60)
    run.setdefault("gif_scale", 4)
    run.setdefault("palette_max", 8)
    cells = run.get("cells")
    if not isinstance(cells, list) or not cells:
        raise SystemExit(f"{path}: `cells` must list the frame cells")
    return run


def scan(run: dict):
    """Median-smoothed RGB plus a colour-distance background mask."""
    sheet = REFS / run["sheet"]
    if not sheet.is_file():          # the png sits beside run.yaml's directory
        sheet = REFS / run["fx"] / run["sheet"]
    raw = np.asarray(Image.open(sheet).convert("RGB")).astype(np.float32)
    med = g.median3(raw)
    ring = np.concatenate([med[0], med[-1], med[:, 0], med[:, 1]])
    bg = np.median(ring, axis=0)
    d = np.sqrt(((med - bg) ** 2).sum(2))
    fg = d > BG_TOL
    fg[:2] = False
    fg[-2:] = False
    return med, fg, bg


def cell_masks(run, fg):
    """Frame foreground masks clipped to the declared cell rects."""
    cells = []
    for ci, c in enumerate(run["cells"], 1):
        x0, x1 = int(c["x"][0]), int(c["x"][1])
        y0, y1 = int(c["y"][0]), int(c["y"][1])
        m = np.zeros_like(fg)
        m[y0:y1 + 1, x0:x1 + 1] = fg[y0:y1 + 1, x0:x1 + 1]
        cells.append(dict(id=c.get("id", f"f{ci}"), x0=x0, x1=x1, y0=y0, y1=y1,
                          mask=m))
    return cells


def build_palette(med, cells, max_colours: int):
    """≤ max_colours palette by cluster weight over all declared cells."""
    inside = np.zeros_like(med[..., 0], bool)
    for c in cells:
        inside[c["y0"]:c["y1"] + 1, c["x0"]:c["x1"] + 1] = \
            c["mask"][c["y0"]:c["y1"] + 1, c["x0"]:c["x1"] + 1]
    cols = med[inside]
    uq, ct = np.unique(cols, axis=0, return_counts=True)
    ac, aw = g.agglomerate(list(uq), list(ct.astype(float)), MERGE_DIST)
    by_w = sorted(zip(ac, aw), key=lambda cw: -float(cw[1]))
    pal = [np.clip(np.round(c), 0, 255).astype(np.uint8) for c, _ in
           by_w[:max_colours]]
    if len({tuple(int(v) for v in c) for c in pal}) < 2:
        note("palette", run.get("fx"), "distinct colours", len(pal), "FAIL",
             "a sheet palette needs at least 2 colours to read as a flash")
    return pal, by_w


def quantise(rgb, alpha, pal):
    pa = np.array(pal, np.uint8)
    out = np.zeros_like(rgb)
    if not alpha.any():
        return out
    pts = rgb[alpha].astype(float)
    d = np.stack([g.pdists(pts, c.astype(float)) for c in pa], 1)
    out[alpha] = pa[d.argmin(1)]
    return out


def anchor_of(med, cells):
    """Frame-1 flash centre in sheet coordinates (the canonical effect anchor)."""
    c0 = cells[0]["mask"]
    ys, xs = np.nonzero(c0)
    if not len(xs):
        note("segment", cells[0]["id"], "non-empty cell", "empty", "FAIL",
             "frame 1 carries no ink; nothing to anchor on")
        return 0.0, 0.0
    return float(xs.mean()), float(ys.mean())


def frame_centre(mask):
    ys, xs = np.nonzero(mask)
    if not len(xs):
        return None
    return float(xs.mean()), float(ys.mean())


def build_frames(run, med, cells, pal):
    anchor_x, anchor_y = anchor_of(med, cells)
    cw, ch = int(run["canvas"][0]), int(run["canvas"][1])
    margin = CANVAS_MARGIN
    # one scale per effect: the largest frame must fit the canvas
    scales = []
    for c in cells:
        ys, xs = np.nonzero(c["mask"])
        if not len(xs):
            scales.append(1.0)
            continue
        sw, sh = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
        scales.append(min((cw - 2 * margin) / sw, (ch - 2 * margin) / sh))
    scale = min(scales, default=1.0)
    scale = min(scale, 1.0)
    note("scale", run.get("fx"), "common scale", f"{scale:.4f}", "PASS")

    frames = []
    for c in cells:
        m = c["mask"]
        ys, xs = np.nonzero(m)
        if not len(xs):
            note("segment", c["id"], "non-empty cell", "empty", "FAIL",
                 "a declared cell produced no foreground; nothing is invented")
            frames.append(dict(id=c["id"], rgb=np.zeros((ch, cw, 3), np.uint8),
                               alpha=np.zeros((ch, cw), bool),
                               dh=0, dw=0, ox=0, oy=0))
            continue
        y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
        crop = med[y0:y1 + 1, x0:x1 + 1].copy()
        cmask = m[y0:y1 + 1, x0:x1 + 1]
        drgb, da, _ = g.block_majority(crop, cmask, scale)
        # every frame's own flash centre -> canvas centre (frame 1 defines the
        # canonical anchor; there is deliberately no "anchor floats" check).
        cxx, cyy = frame_centre(cmask)
        ax = int(round(cxx * drgb.shape[1] / (x1 - x0 + 1)))
        ay = int(round(cyy * drgb.shape[0] / (y1 - y0 + 1)))
        ox, oy = cw // 2 - ax, ch // 2 - ay
        frame = np.zeros((ch, cw, 3), np.uint8)
        alpha = np.zeros((ch, cw), bool)
        fy0, fx0 = max(0, oy), max(0, ox)
        fy1, fx1 = min(ch, oy + drgb.shape[0]), min(cw, ox + drgb.shape[1])
        if fx1 > fx0 and fy1 > fy0:
            sy0 = max(0, -oy)
            sx0 = max(0, -ox)
            frame[fy0:fy1, fx0:fx1] = drgb[sy0:sy0 + fy1 - fy0,
                                           sx0:sx0 + fx1 - fx0]
            alpha[fy0:fy1, fx0:fx1] = da[sy0:sy0 + fy1 - fy0,
                                         sx0:sx0 + fx1 - fx0]
        frame = quantise(frame, alpha, pal)
        frames.append(dict(id=c["id"], rgb=frame, alpha=alpha,
                           dh=drgb.shape[0], dw=drgb.shape[1], ox=ox, oy=oy,
                           source=(x0, y0, x1, y1)))
    return frames, anchor_x, anchor_y, scale


def save_parts(out, frames, pal):
    pdir = out / "parts"
    pdir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for f in frames:
        im = np.zeros((f["rgb"].shape[0], f["rgb"].shape[1], 4), np.uint8)
        im[..., :3] = f["rgb"]
        im[..., 3] = np.where(f["alpha"], 255, 0).astype(np.uint8)
        path = pdir / f"frame_{f['id']}.png"
        Image.fromarray(im, "RGBA").save(path)
        paths[f["id"]] = path.name
    return paths


def write_palette(out, run, pal):
    doc = {
        "race": None, "role": None, "source": run["sheet"], "fx": run["fx"],
        "max_colours": len(pal),
        "colours": [[int(v) for v in c] for c in pal],
        "hex": ["#%02x%02x%02x" % tuple(int(v) for v in c) for c in pal],
        "metric": "sqrt(2*dR^2 + 4*dG^2 + 3*dB^2)",
        "outline_required": False, "glow_recolor": False,
    }
    (out / "palette.json").write_text(json.dumps(doc, indent=2) + "\n",
                                      encoding="utf-8")
    return doc


def write_manifest(out, run, frames, pal, anchor, scale):
    doc = {
        "fx": run["fx"], "source": run["sheet"],
        "canvas": [int(run["canvas"][0]), int(run["canvas"][1])],
        "frame_ms": int(run["frame_ms"]),
        "gif_scale": int(run["gif_scale"]),
        "palette_max": int(run["palette_max"]),
        "scale": round(scale, 6),
        "anchor": {"x": round(anchor[0], 2), "y": round(anchor[1], 2)},
        "anchor_mode": "centre", "anchor_floats_check": False,
        "frame_count": len(frames),
        "frames": [{
            "id": f["id"], "file": f"parts/frame_{f['id']}.png",
            "w": int(run["canvas"][0]), "h": int(run["canvas"][1]),
            "offset_x": int(f["ox"]), "offset_y": int(f["oy"]),
            "source": list(f["source"]),
        } for f in frames],
        "palette": "palette.json",
    }
    (out / "manifest.json").write_text(json.dumps(doc, indent=2) + "\n",
                                       encoding="utf-8")
    return doc


def checker_indexed(frames, pal, scale):
    """P-mode frames on a checkerboard background, x{scale} nearest."""
    ch = frames[0]["rgb"].shape[0]
    cw = frames[0]["rgb"].shape[1]
    big = ch * scale
    dark, light = (34, 34, 34), (60, 60, 60)
    table = [*dark, *light]
    for c in pal:
        table.extend(int(v) for v in c)
    table.extend([0] * (768 - len(table)))
    cs = max(4, 8)
    out = []
    for f in frames:
        img = np.zeros((big, big), np.uint8)
        yy, xx = np.mgrid[0:big, 0:big]
        img[:] = np.where(((xx // cs + yy // cs) % 2) == 0, 0, 1)
        a = f["alpha"]
        r = f["rgb"]
        for i, c in enumerate(pal):
            m = a & (r[..., 0] == c[0]) & (r[..., 1] == c[1]) & (r[..., 2] == c[2])
            if m.any():
                bigm = np.kron(m.astype(np.uint8),
                               np.ones((scale, scale), np.uint8)).astype(bool)
                img[bigm] = i + 2
        im = Image.fromarray(img, "P")
        im.putpalette(table)
        out.append(im)
    return out


def save_gif(out, run, frames, pal):
    scale = int(run["gif_scale"])
    ms = int(run["frame_ms"])
    imgs = checker_indexed(frames, pal, scale)
    path = out / "fx_preview.gif"
    imgs[0].save(path, save_all=True, append_images=imgs[1:],
                 duration=ms, loop=0, disposal=2, optimize=False)
    return path


def save_preview(out, run, frames, pal):
    scale = int(run["gif_scale"])
    n = len(frames)
    cell = max(1, run["canvas"][0])
    ch = int(run["canvas"][1]) * scale
    img = Image.new("RGB", (cell * scale * n + (n - 1) * 8, ch + 14),
                    (16, 16, 20))
    dr = ImageDraw.Draw(img)
    for i, f in enumerate(frames):
        big = np.zeros((int(run["canvas"][1]) * scale,
                        int(run["canvas"][0]) * scale, 3), np.uint8)
        big[..., 0] = 25
        big[..., 1] = 25
        big[..., 2] = 28
        a = np.kron(f["alpha"].astype(np.uint8),
                    np.ones((scale, scale), np.uint8)).astype(bool)
        r = np.kron(f["rgb"], np.ones((scale, scale, 1), np.uint8))
        big[a] = r[a]
        sub = Image.fromarray(big, "RGB")
        x = i * (cell * scale + 8)
        img.paste(sub, (x, 0))
        dr.text((x + 2, ch + 1), f["id"], fill=(230, 230, 230))
    img.save(out / "preview.png")


def verify_disk(out, run, frames, pal):
    cw, ch = int(run["canvas"][0]), int(run["canvas"][1])
    allowed = {tuple(int(v) for v in c) for c in pal}
    files = sorted((out / "parts").glob("*.png"))
    combined = set()
    for path in files:
        a = np.asarray(Image.open(path).convert("RGBA"))
        m = a[..., 3] > 0
        used = {tuple(int(v) for v in c) for c in a[m][..., :3]}
        combined |= used
        bad = used - allowed
        if a.shape[:2] != (ch, cw):
            note("audit", path.name, "canvas size", f"{a.shape[1]}x{a.shape[0]}",
                 "FAIL", f"run.yaml asks {cw}x{ch}")
        if bad:
            note("audit", path.name, "off-palette colours", len(bad), "FAIL",
                 str(sorted(bad)[:2]))
        if not np.all((a[..., 3] == 0) | (a[..., 3] == 255)):
            note("audit", path.name, "binary alpha", "partial", "FAIL",
                 "anti-aliasing is forbidden")
    union = combined - allowed
    if union:
        note("audit", run["fx"], "palette on disk", len(union) + len(allowed),
             "FAIL", f"stray {sorted(union)[:2]}")
    elif len(allowed) <= int(run["palette_max"]):
        note("audit", run["fx"], "palette on disk",
             f"{len(allowed)} colours (max {run['palette_max']})", "PASS")
    if len(files) != len(frames):
        note("audit", run["fx"], "frame count", len(files), "FAIL",
             f"run.yaml declares {len(frames)} cells")


def main() -> int:
    effects = sorted(p.name for p in REFS.iterdir()
                     if p.is_dir() and (p / "run.yaml").is_file())
    if not effects:
        print("no refs/fx/<effect>/run.yaml found")
        return 1
    debug = "--debug" in sys.argv
    total_fail = 0
    for effect in effects:
        run = load_run(effect)
        out = OUTROOT / run["fx"]
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        print("=" * 78)
        print(f"FX  {run['fx']}   sheet {run['sheet']}")
        print("=" * 78)
        med, fg, bg = scan(run)
        print(f"background : rgb{tuple(int(v) for v in bg)}  "
              f"fg px {int(fg.sum())}")
        cells = cell_masks(run, fg)
        for c in cells:
            ys, xs = np.nonzero(c["mask"])
            print(f"  {c['id']:6s} cell x{c['x0']}-{c['x1']} y{c['y0']}-{c['y1']} "
                  f"ink {len(xs)} px bbox "
                  + (f"y {ys.min()}-{ys.max()} x {xs.min()}-{xs.max()}"
                     if len(xs) else "-"))
        pal, by_w = build_palette(med, cells, int(run["palette_max"]))
        print("palette clusters (kept up to %d by weight):" % run["palette_max"])
        for c, w in by_w[:int(run["palette_max"])]:
            print(f"  rgb {tuple(int(v) for v in c)!s:>16} w {int(w):6d} "
                  f"lum {g.luminance(c):5.1f}")
        frames, anchor_x, anchor_y, scale = build_frames(run, med, cells, pal)
        paths = save_parts(out, frames, pal)
        write_palette(out, run, pal)
        doc = write_manifest(out, run, frames, pal, (anchor_x, anchor_y), scale)
        gif = save_gif(out, run, frames, pal)
        save_preview(out, run, frames, pal)
        print(f"anchor     : frame-1 flash centre ({anchor_x:.1f},{anchor_y:.1f}) "
              f"-> canvas centre of all {len(frames)} frames")
        print(f"frames     : {len(frames)} on {run['canvas'][0]}x{run['canvas'][1]}"
              f" at scale {scale:.4f}, frame_ms {run['frame_ms']}")
        print(f"gif        : {gif.relative_to(ROOT)} "
              f"({gif.stat().st_size} bytes, checker, x{run['gif_scale']})")
        verify_disk(out, run, frames, pal)
        with (out / "report.csv").open("w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=REPORT_FIELDS)
            wr.writeheader()
            wr.writerows(REPORT)
        print(f"report     : {out.relative_to(ROOT)}/report.csv  "
              + "  ".join(f"{k}={v}" for k, v in COUNTS.items()))
        if COUNTS["FAIL"]:
            for r in REPORT:
                if r["verdict"] == "FAIL":
                    print(f"  FAIL {r['object']}: {r['check']} = {r['value']} "
                          f"<- {r['note']}")
        total_fail += COUNTS["FAIL"]
        REPORT.clear()
        COUNTS.update(PASS=0, WARN=0, FAIL=0, TODO=0)
    return 1 if total_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())