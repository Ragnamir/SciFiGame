#!/usr/bin/env python3
"""Deterministic sheet cutter for the vision-first sprite pipeline.

On a vision verdict of ``pass`` this module turns the sheet and the verdict
coordinates into the asset set with no LLM calls and no heuristic branching:

    sheet.png + verdict.json
        -> per frame: crop the verdict rectangle -> drop the background
           (border colour, 4-connected components) -> trim to the ink bbox
           -> nearest-colour remap onto the 5-role palette
        -> parts/<name>.png           (or parts/<class>/<name>.png)
        -> palette.json, parts.json, anchors.json
        -> report.csv, anchor_preview.png, test_assembly.png

Run artifacts are written under ``--out``; the source run directory is never
modified.

    python3 asset_pipeline/cut.py <run_dir> --race hive --role runner
    python3 asset_pipeline/cut.py <run_dir> --out build/hive_runner
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PALETTE_ROLES = ("outline", "shadow", "base", "accent", "highlight")
BG_TOL = 20.0
BG_TEXT_TOL = 1.5
MERGE_DIST = 30.0
NOISE_SHARE = 0.004
MIN_COMPONENT = 40
REPORT_FIELDS = ("stage", "object", "check", "value", "verdict", "note")


class CutError(ValueError):
    """Raised when the sheet or the verdict cannot be cut."""


# ---------------------------------------------------------------------------
# colour helpers (same metric as the legacy sprite_pipeline)
# ---------------------------------------------------------------------------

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


def hex_colour(c) -> str:
    r, g, b = (int(round(v)) for v in c[:3])
    return f"#{r:02x}{g:02x}{b:02x}"


# ---------------------------------------------------------------------------
# segmentation / palette
# ---------------------------------------------------------------------------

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
        q = deque([(int(sy), int(sx))])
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


def border_bg(rgb: np.ndarray) -> np.ndarray:
    ring = np.concatenate([
        rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1],
    ])
    return np.median(ring, axis=0)


def foreground(rgb: np.ndarray, bg: np.ndarray, tol: float = BG_TOL) -> np.ndarray:
    """Ink mask: pixels away from the background, minus detached speckles."""
    d = np.sqrt(((rgb.astype(np.float32) - bg) ** 2).sum(2))
    fg = d > tol
    lab, areas, n = components(fg, min_area=MIN_COMPONENT)
    if n == 0:
        return fg
    return lab > 0


def agglomerate(cols, wts, thr=MERGE_DIST):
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
                    for j in grid.get((key[0] + dx, key[1] + dy,
                                       key[2] + dz), ()):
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


def build_palette(samples: list[tuple[np.ndarray, np.ndarray]]) -> dict:
    """Derive one 5-colour role palette from all foreground pixels of a sheet.

    ``samples`` is a list of ``(rgb, alpha)`` pairs.  Colours are merged with
    the legacy metric, then the five roles are assigned by luminance/saturation:
    outline (darkest), highlight (lightest), accent (saturated warm colour),
    and a 2-means split of the remaining colours into shadow/base.
    """
    cols, wts = [], []
    for rgb, alpha in samples:
        pix = rgb[alpha]
        if not len(pix):
            continue
        uq, ct = np.unique(pix, axis=0, return_counts=True)
        cols.extend(uq.astype(float))
        wts.extend(ct.astype(float))
    if not cols:
        raise CutError("no foreground pixels to build a palette from")
    cols, wts = agglomerate(cols, wts)
    total = float(sum(wts))
    keep = [i for i in range(len(cols))
            if wts[i] >= max(3.0, NOISE_SHARE * total)]
    if len(keep) < 5:
        keep = list(range(len(cols)))

    order = sorted(keep, key=lambda i: float(luminance(cols[i])))
    outline = cols[order[0]]
    highlight = cols[order[-1]]
    pool = order[1:-1]
    reds = [i for i in pool
            if hue_of(cols[i]) >= 330 or hue_of(cols[i]) <= 15]
    wmax = max((wts[i] for i in reds), default=0.0)
    reds = [i for i in reds
            if wts[i] >= 0.10 * wmax and luminance(cols[i]) >= 25]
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
    pal = {k: np.clip(np.round(v), 0, 255).astype(np.uint8)
           for k, v in (("outline", outline), ("shadow", shadow),
                        ("base", base), ("accent", accent),
                        ("highlight", highlight))}
    return {
        "roles": {k: [int(v) for v in pal[k]] for k in PALETTE_ROLES},
        "hex": {k: hex_colour(pal[k]) for k in PALETTE_ROLES},
        "metric": "sqrt(2*dR^2 + 4*dG^2 + 3*dB^2)",
    }


def quantise(rgb, alpha, pal):
    out = np.zeros_like(rgb)
    if not alpha.any():
        return out
    pa = np.array([pal[k] for k in PALETTE_ROLES], np.uint8)
    pts = rgb[alpha].astype(float)
    d = np.stack([pdists(pts, c) for c in pa.astype(float)], 1)
    out[alpha] = pa[d.argmin(1)]
    return out


# ---------------------------------------------------------------------------
# verdict / sheet handling
# ---------------------------------------------------------------------------

def load_sheet(path: Path | str) -> np.ndarray:
    path = Path(path)
    if not path.is_file():
        raise CutError(f"sheet not found: {path}")
    im = Image.open(path).convert("RGBA")
    arr = np.asarray(im).astype(np.uint8)
    return arr


def load_verdict(path: Path | str) -> dict:
    path = Path(path)
    if not path.is_file():
        raise CutError(f"verdict not found: {path}")
    try:
        verdict = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CutError(f"verdict is not valid JSON: {exc}") from exc
    if not isinstance(verdict, dict):
        raise CutError("verdict must be a JSON object")
    return verdict


def _frames_of(verdict: dict) -> list[dict]:
    frames = verdict.get("frames")
    if not isinstance(frames, list) or not frames:
        raise CutError("verdict has no frames")
    out = []
    seen = set()
    for i, frame in enumerate(frames):
        if not isinstance(frame, dict):
            raise CutError(f"frame #{i} is not an object")
        fid = frame.get("id")
        if not fid or fid in seen:
            raise CutError(f"frame #{i} has a missing or duplicate id: {fid!r}")
        seen.add(fid)
        rect = frame.get("rect")
        if (not isinstance(rect, (list, tuple)) or len(rect) != 4
                or not all(isinstance(v, (int, float)) for v in rect)):
            raise CutError(f"frame {fid!r} has no valid rect: {rect!r}")
        out.append(frame)
    return out


def _frame_mask(rgba: np.ndarray, frame: dict, bg) -> tuple[np.ndarray, np.ndarray, dict]:
    """Crop one frame rect, drop the background and trim to the ink bbox.

    Returns ``(part_rgb, part_mask, geom)`` where ``geom`` records the sheet
    rect, the trim box (part-local coordinates, inclusive) and the real cut
    part size in pixels.
    """
    H, W, _ = rgba.shape
    rgb = rgba[..., :3]
    alpha = rgba[..., 3] > 0
    if not alpha.any():
        alpha = np.ones((H, W), bool)  # opaque sheet: background is colour
    fid = frame["id"]
    x0, y0, x1, y1 = (int(round(v)) for v in frame["rect"])
    if x0 < 0 or y0 < 0 or x1 > W or y1 > H or x1 <= x0 or y1 <= y0:
        raise CutError(
            f"frame {fid!r} rect {frame['rect']} is outside the {W}x{H} sheet")
    crop_rgb = rgb[y0:y1, x0:x1]
    crop_alpha = alpha[y0:y1, x0:x1]
    mask = foreground(crop_rgb, bg) & crop_alpha
    tx0, ty0, tx1, ty1 = _trim(mask, frame["rect"])
    part_rgb = crop_rgb[ty0:ty1 + 1, tx0:tx1 + 1]
    part_mask = mask[ty0:ty1 + 1, tx0:tx1 + 1]
    ph, pw = part_mask.shape
    geom = {
        "rect": [x0, y0, x1, y1],
        "trim": (tx0, ty0, tx1, ty1),
        "size": (pw, ph),
    }
    return part_rgb, part_mask, geom


def _anchor_to_part(anchor: dict, rect, trim, fid: str) -> dict:
    """Recalculate an anchor into part-local coordinates.

    ``anchor_part = anchor_sheet - rect_xy0 - trim_xy0``.  Only the shape is
    validated here; whether the result really lies inside the cut part is
    checked against the trimmed pixel size when the report is written.
    """
    if not isinstance(anchor, dict):
        raise CutError(f"frame {fid!r} has no anchor object")
    if not anchor:
        raise CutError(f"frame {fid!r} has an empty anchor object")
    rx, ry = float(rect[0]), float(rect[1])
    tx, ty = float(trim[0]), float(trim[1])
    out = {}
    for key, value in anchor.items():
        if not (isinstance(value, (list, tuple)) and len(value) == 2
                and all(isinstance(v, (int, float)) for v in value)):
            raise CutError(
                f"frame {fid!r} anchor {key!r} is not a coordinate pair: "
                f"{value!r}")
        out[key] = [round(float(value[0]) - rx - tx, 2),
                    round(float(value[1]) - ry - ty, 2)]
    return out


def anchor_inside(ax: float, ay: float, w: int, h: int) -> bool:
    """True when a part-local anchor lies inside a ``w`` x ``h`` cut part.

    The part covers the continuous extent ``[-0.5, w - 0.5]`` so a point on the
    edge (or a float anchor rounded onto it) is accepted, while a point past the
    trim edge is rejected.  The looser sheet rect must never be used here: the
    trim removes a transparent border, and an anchor in that border points at
    nothing once the part is assembled.
    """
    return -0.5 <= ax <= w - 0.5 and -0.5 <= ay <= h - 0.5


def _trim(alpha: np.ndarray, rect: list[float], slack: int = 0):
    """Trim the mask to its ink bbox; return rect-relative trim offsets."""
    if not alpha.any():
        raise CutError(f"frame rect {rect} contains no foreground pixels")
    x0, y0, x1, y1 = bbox(alpha)
    h, w = alpha.shape
    x0 = max(0, x0 - slack)
    y0 = max(0, y0 - slack)
    x1 = min(w - 1, x1 + slack)
    y1 = min(h - 1, y1 + slack)
    return (x0, y0, x1, y1)


def cut_run(run_dir: Path | str, out_dir: Path | str, *,
            race: str | None = None, role: str | None = None,
            verdict_name: str = "verdict.json",
            resolved_name: str = "verdict.resolved.json",
            use_resolved: bool = True,
            sheet_name: str = "sheet.png") -> dict:
    """Cut a pass verdict into parts, palette, anchors and previews.

    When ``verdict.resolved.json`` exists it is the authoritative verdict and
    is cut instead of the raw ``verdict.json``: the resolved file already folds
    in any tie-break, so the report, the decision and the cut always agree.

    A ``fail`` verdict is an expected outcome (there are no frame
    coordinates to cut): nothing is written and the returned summary has
    ``cut: False``.
    """
    run_dir = Path(run_dir)
    out_dir = Path(out_dir)
    resolved_path = run_dir / resolved_name
    if use_resolved and resolved_path.is_file():
        verdict_path = resolved_path
    else:
        verdict_path = run_dir / verdict_name
    verdict = load_verdict(verdict_path)
    race = race or verdict.get("race") or run_dir.parent.parent.name
    role = role or verdict.get("role") or run_dir.parent.name

    summary = {
        "race": race,
        "role": role,
        "run": str(run_dir),
        "source": verdict_path.name,
        "verdict": verdict.get("verdict"),
        "cut": False,
        "parts": [],
        "palette": None,
    }
    if verdict.get("verdict") != "pass":
        return summary

    sheet_path = run_dir / sheet_name
    rgba = load_sheet(sheet_path)
    bg = border_bg(rgba[..., :3])

    frames = _frames_of(verdict)

    raw_parts = []
    samples = []
    report = []
    for frame in frames:
        fid = frame["id"]
        cls = frame.get("class") or "body"
        part_rgb, part_mask, geom = _frame_mask(rgba, frame, bg)
        raw_parts.append({
            "id": fid,
            "class": cls,
            "rgb": part_rgb,
            "mask": part_mask,
            "trim": geom["trim"],
            "rect": geom["rect"],
            "size": geom["size"],
            "anchor": _anchor_to_part(frame.get("anchor"), geom["rect"],
                                      geom["trim"], fid),
        })
        samples.append((part_rgb, part_mask))

    palette = build_palette(samples)
    out_dir.mkdir(parents=True, exist_ok=True)
    parts_dir = out_dir / "parts"
    parts_dir.mkdir(parents=True, exist_ok=True)

    used_names = set()
    part_entries = []
    anchors = {"frames": {}}
    for part in raw_parts:
        fid = part["id"]
        name = fid
        if name in used_names:
            raise CutError(f"duplicate part name: {name}")
        used_names.add(name)
        qrgb = quantise(part["rgb"], part["mask"], palette["roles"])
        h, w = part["mask"].shape
        tile = np.zeros((h, w, 4), np.uint8)
        tile[..., :3] = qrgb
        tile[..., 3] = np.where(part["mask"], 255, 0).astype(np.uint8)
        rel = Path("parts") / f"{name}.png"
        Image.fromarray(tile, "RGBA").save(out_dir / rel)
        part_entries.append({
            "name": name,
            "class": part["class"],
            "file": rel.as_posix(),
            "pixel_size": [w, h],
            "sheet_rect": part["rect"],
            "trim": list(part["trim"]),
        })
        anchors["frames"][name] = part["anchor"]
        report.append({
            "stage": "cut",
            "object": name,
            "check": "part written",
            "value": f"{w}x{h}",
            "verdict": "PASS",
            "note": "",
        })
        # Anchor bounds are checked against the real trimmed part size, never the
        # looser sheet rect: a point inside the rect can still land on the
        # transparent border the trim removed.
        for key, (ax, ay) in part["anchor"].items():
            inside = anchor_inside(ax, ay, w, h)
            report.append({
                "stage": "cut",
                "object": name,
                "check": f"anchor {key} inside part",
                "value": f"({ax}, {ay}) part={w}x{h}",
                "verdict": "PASS" if inside else "FAIL",
                "note": ("" if inside else
                         f"anchor outside the {w}x{h} cut part "
                         f"(sheet rect {part['rect']})"),
            })

    palette_path = out_dir / "palette.json"
    palette_path.write_text(json.dumps({
        "race": race,
        "role": role,
        "source": sheet_path.name,
        **palette,
    }, indent=2) + "\n", encoding="utf-8")

    parts_path = out_dir / "parts.json"
    parts_path.write_text(json.dumps({
        "race": race,
        "role": role,
        "sheet": sheet_path.name,
        "status": "cut",
        "parts": part_entries,
    }, indent=2) + "\n", encoding="utf-8")

    anchors_path = out_dir / "anchors.json"
    anchors_path.write_text(json.dumps({
        "race": race,
        "role": role,
        "sheet": sheet_path.name,
        "source": "verdict",
        **anchors,
    }, indent=2) + "\n", encoding="utf-8")

    with (out_dir / "report.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=REPORT_FIELDS)
        writer.writeheader()
        writer.writerows(report)

    _anchor_preview(out_dir, raw_parts, anchors, palette)
    _test_assembly(out_dir, raw_parts, anchors, palette)

    summary.update({
        "cut": True,
        "parts": [e["name"] for e in part_entries],
        "palette": palette["hex"],
        "out": str(out_dir),
    })
    return summary


def _render_part(part, palette) -> Image.Image:
    qrgb = quantise(part["rgb"], part["mask"], palette["roles"])
    h, w = part["mask"].shape
    tile = np.zeros((h, w, 4), np.uint8)
    tile[..., :3] = qrgb
    tile[..., 3] = np.where(part["mask"], 255, 0).astype(np.uint8)
    return Image.fromarray(tile, "RGBA")


def _anchor_preview(out_dir: Path, raw_parts, anchors, palette) -> None:
    images = []
    for part in raw_parts:
        im = _render_part(part, palette).convert("RGB")
        dr = ImageDraw.Draw(im)
        for key, (ax, ay) in anchors["frames"][part["id"]].items():
            dr.line([(ax - 3, ay), (ax + 3, ay)], fill=(255, 0, 255))
            dr.line([(ax, ay - 3), (ax, ay + 3)], fill=(255, 0, 255))
        images.append(im)
    if not images:
        return
    pad = 8
    W = sum(im.width for im in images) + pad * (len(images) + 1)
    H = max(im.height for im in images) + pad * 2
    sheet = Image.new("RGB", (W, H), (40, 40, 40))
    x = pad
    for im in images:
        sheet.paste(im, (x, pad))
        x += im.width + pad
    sheet.save(out_dir / "anchor_preview.png")


def _test_assembly(out_dir: Path, raw_parts, anchors, palette) -> None:
    """Lay all parts on one canvas with their anchors marked."""
    if not raw_parts:
        return
    pad = 8
    W = sum(p["mask"].shape[1] for p in raw_parts) + pad * (len(raw_parts) + 1)
    H = max(p["mask"].shape[0] for p in raw_parts) + pad * 2
    sheet = Image.new("RGB", (W, H), (40, 40, 40))
    dr = ImageDraw.Draw(sheet)
    x = pad
    for part in raw_parts:
        im = _render_part(part, palette)
        sheet.paste(im, (x, pad + (H - pad * 2 - im.height) // 2), im)
        for key, (ax, ay) in anchors["frames"][part["id"]].items():
            px = x + ax
            py = pad + (H - pad * 2 - im.height) // 2 + ay
            dr.line([(px - 3, py), (px + 3, py)], fill=(255, 0, 255))
            dr.line([(px, py - 3), (px, py + 3)], fill=(255, 0, 255))
        x += im.width + pad
    sheet.save(out_dir / "test_assembly.png")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run_dir", help="directory with sheet.png and verdict.json")
    parser.add_argument("--out", default=None,
                        help="output directory (default: <run_dir>/cut)")
    parser.add_argument("--race", default=None)
    parser.add_argument("--role", default=None)
    parser.add_argument("--verdict", default="verdict.json")
    parser.add_argument("--resolved-name", default="verdict.resolved.json",
                        help="authoritative resolved verdict, used when present")
    parser.add_argument("--no-resolved", action="store_true",
                        help="ignore verdict.resolved.json and cut --verdict")
    parser.add_argument("--sheet", default="sheet.png")
    args = parser.parse_args(argv)

    run_dir = Path(args.run_dir)
    out_dir = Path(args.out) if args.out else run_dir / "cut"
    try:
        summary = cut_run(run_dir, out_dir, race=args.race, role=args.role,
                          verdict_name=args.verdict,
                          resolved_name=args.resolved_name,
                          use_resolved=not args.no_resolved,
                          sheet_name=args.sheet)
    except (CutError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if (summary["cut"] or summary["verdict"] != "pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
