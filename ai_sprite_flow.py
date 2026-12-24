"""AI sprite-sheet flow: request builder + structural reviewer + handoff.

This is the first runnable version of the hybrid sheet-generation flow.
The text-to-image model is *blind* (it cannot verify its output), so the
programmatic reviewer reuses the same segmentation/binding code the real
pipeline runs (``sprite_pipeline.py``) and only a candidate that passes
review is handed off to ``analyze``.

Subcommands
-----------
brief <race> <role>        LLM-authored text brief (style + per-part description)
requests <race> <role>     build a request bundle in refs/incoming/<race>/<role>/
generate <race> <role>     POST the bundle to the image model, review, iterate
inspect <race> <role> <sheet>  LLM per-slot presence + style gate (pre-asset gate)
review <race> <role> <sheet>  score a candidate sheet against the run contract
handoff <race> <role> <sheet>  copy an accepted sheet into refs and print next steps
run <race> <role>          brief -> request -> generate -> inspect -> handoff ->
                           analyze -> finalize -> verify (end to end)
selfcheck                run the reviewer against gold sheets and a broken sheet

The invisible API stage (POSTing the bundle to the image model) is left as a
hook: the generator writes ``response.json`` wherever the provider drops it.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import sprite_pipeline as sp

ROOT = Path(__file__).resolve().parent

# Vision reviewer defaults; overridden by [llm] in config.toml or VISION_* env.
VISION_DEFAULTS = {
    "model": "deepseek-v4.1-flash-1017",
    "base_url": "https://plusvibeapi.ru/v1",
    # Lossless 1024 keeps grid-critical verdicts accurate.  The 768/JPEG q85
    # variant (2026-12-18 A/B) cut the payload ~91% but showed a mixed/negative
    # accuracy signal (layout-mismatch and helmet-vs-bare-head findings only in
    # the downscaled arm, melee style_match 0.72 -> 0.55), so it was reverted;
    # see IMAGE_MODEL_FLOW.md section 10.
    "max_side": 1024,
    "timeout": 300,
    # Kept for gateways that honour it; the current one does not.  Its
    # ``GET /v1/models`` entry marks reasoning_effort as
    # ``{"mode": "ignored", "values": []}``, so every rung below runs the same
    # upstream request regardless of this value: the 314 -> 11,898 completion
    # token spread on the same gold sheet is the model's own variance, not the
    # effort setting.
    "reasoning_effort": "none",
    # Without reasoning the JSON answer is a few hundred tokens; the budget is
    # still generous so a raised effort or a long sheet cannot truncate it.
    "max_tokens": 12288,
    "token_ceiling": 32768,
    # Wall-clock ceiling for one vision pass.  The same gold sheet, same
    # request, measured 4.4s / 74.8s / 206.6s on three cold runs (completion
    # tokens 248 / 1247 / 1959), so the ladder must be able to stop instead of
    # waiting the variance out; a timed-out pass falls back to the
    # programmatic verdict instead of blocking the run.
    "deadline": 150,
    "fast_model": "",
    "image_quality": 0,
}

# Version tag folded into vision/brief cache keys so a prompt or schema change
# invalidates old cached verdicts.
VISION_CACHE_VERSION = "v2-compact-first"
FINGERPRINT_CACHE_VERSION = "v1"
BRIEF_CACHE_VERSION = "v1"
PROBE_TTL = 86400
_CACHE_LOCK = threading.Lock()


def _cache_enabled():
    return os.environ.get("SPRITE_NO_CACHE", "").lower() not in (
        "1", "true", "yes")


def _file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _text_sha256(text):
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def _cache_read(path):
    if not _cache_enabled() or not Path(path).is_file():
        return None
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return None


def _stage(timings, name, started):
    """Record one stage's wall-clock seconds; returns the next start mark.

    Phase 0 of the acceleration plan measures every stage so a later
    optimization can be compared against a recorded baseline instead of a
    memory.  ``timings`` is the dict written to attempt.json / inspect.json.
    """
    timings[name] = round(time.time() - started, 2)
    return time.time()


def _cache_write(path, payload):
    if not _cache_enabled():
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    tmp.replace(path)

# race (spec id) -> style-origin base name
RACE_STYLE = {
    "rebels": "rebel",
    "hive": "hive",
    "mech": "robot",
    "xenos": "alien",
    "undying": "undead",
}
# spec race -> generator directory name (mirrors contracts/asset_alias.json)
RACE_DIR = {
    "rebels": "rebels",
    "hive": "swarm",
    "mech": "mech",
    "xenos": "xenos",
    "undying": "undying",
}

# The measured reference profiles from refs/style_analysis.md (mean, sat, dark%).
# ``bg`` is the perimeter-median RGB of the style origin: the actual flat
# backdrop the sheet must reproduce.  It is a dark neutral grey, clearly
# lighter than the near-black ink -- NOT a near-black field.  Every text stage
# (brief, prompt, layout, vision judge) reads the target from here so the
# model is never told to paint a background the reference does not have.
STYLE_PROFILE = {
    "rebel": {"ml": 70.0, "ms": 0.10, "dark": 7.0, "bg": (70, 70, 70)},
    "robot": {"ml": 72.0, "ms": 0.18, "dark": 10.0, "bg": (64, 68, 71)},
    "hive": {"ml": 76.0, "ms": 0.07, "dark": 9.0, "bg": (76, 76, 76)},
    "alien": {"ml": 78.0, "ms": 0.11, "dark": 9.0, "bg": (80, 80, 79)},
    "undead": {"ml": 50.0, "ms": 0.05, "dark": 85.0, "bg": (39, 39, 39)},
}

TOL = {
    "lum": 14.0,
    "sat": 0.08,
    "dark": 16.0,
    "palette": 0.28,
    "style_min": 0.40,
}


def _bg_spec(style_name):
    """(rgb, luminance) of the style origin's flat backdrop."""
    prof = STYLE_PROFILE.get(style_name, STYLE_PROFILE["rebel"])
    rgb = tuple(int(c) for c in prof.get("bg", (70, 70, 70)))
    lum = round(0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2])
    return rgb, lum


def _bg_phrase(style_name):
    """One concrete sentence describing the real backdrop target."""
    rgb, lum = _bg_spec(style_name)
    return (
        f"flat uniform neutral-grey background (#{rgb[0]:02x}{rgb[1]:02x}"
        f"{rgb[2]:02x}, luminance ~{lum}), clearly lighter than the near-black "
        f"ink and measurably separated from it; no gradient, vignette, "
        f"texture, seam or cast shadow"
    )


REQUIREMENTS = [
    "one isolated figure per cell, no touching neighbours, no shared outlines",
    "no cast shadows under the figures; keep the ground clean",
    "side view, a single pose per cell, figure fully inside its cell",
    "hard 1px outline, clean posterised flat tones, no anti-aliasing",
    "limited palette, roughly 5 dominant tones; no photographic detail",
    "draw NO cell borders, frames, grid lines, dividers, slot labels or text "
    "from the layout guide: the layout image is only a position map, the "
    "sheet itself is figure art on a seamless background",
]

# Only for roles that carry equipment: body/corpse must stay weapon- and
# helmet-free so the game can composite the separate item/helmet cells.
EQUIPMENT_SEPARATION = (
    "BODY and CORPSE cells show the figure bare-headed with EMPTY hands: draw "
    "NO weapon and NO helmet on the body. The weapon is drawn ONLY in its own "
    "item cell and the helmet ONLY in its own helmet cell; they are composited "
    "onto the body later, so a weapon or helmet baked into a body cell is a "
    "defect. Pose the empty hand as if gripping, but leave it empty."
)

# The empty hands must already match the weapon the role carries, so the
# separately composited item lands in the fists.  The weapon itself is never
# painted on a body cell.
HAND_POSES = {
    "carbine": (
        "Arms and empty hands are posed as if holding a carbine: both hands "
        "in front of the chest, the rear hand closed at the grip near the "
        "chest, the forward hand cupped under the fore-end, elbows bent. The "
        "carbine itself is NOT drawn."
    ),
    "axe": (
        "Arms and empty hands are posed as if gripping an axe haft: two "
        "closed fists held close together in front of the torso at chest "
        "height, one hand above the other as on a haft, elbows bent. The axe "
        "itself is NOT drawn."
    ),
}

LEG_CONTRACT = (
    "Leg shape is consistent in every standing body frame: the same leg "
    "count (two legs for a biped, four for a quadruped), the same joints "
    "(hip, knee, ankle, foot) and the same silhouette in every frame; the "
    "number of legs and joints must never change between frames; no extra, "
    "missing, fused or duplicated limbs."
)

CROUCH_EMPTY_RULE = (
    "CROUCH cell is left EMPTY: draw only the flat uniform background in "
    "that cell, no figure, no limbs, no shadow. Only rebels use a crouch "
    "frame."
)


def _has_equipment(run):
    """True when the role carries separate item/helmet cells to composite.

    Only then does the equipment-separation rule (bare head, empty hands,
    weapons/helmets in their own cells) apply.  An equipment-less role such as
    the quadruped ``rebels/runner`` (``equipment: none``) must not be told to
    keep empty hands — it has no hands, and the clause would fight the pose
    contract.
    """
    if str(run.get("equipment", "")).strip().lower() not in ("", "none"):
        return True
    classes = {cls for _, cls in _slot_descriptions(run)}
    return "item" in classes or "helmet" in classes


def _hand_pose(run):
    """The empty-hand pose matching the role's composite item, or None.

    Shooters pose as if holding a carbine; the other equipped fighters pose
    as if gripping an axe haft.  Equipment-less roles (the quadruped runner)
    have no hands, so no hand pose applies.
    """
    if not _has_equipment(run):
        return None
    kinds = {str(v).strip().lower() for v in
             (run.get("item_role") or {}).values()}
    kinds |= {str(v).strip().lower() for v in
              (run.get("item_kind") or {}).values()}
    if "weapon_ranged" in kinds or "ranged" in kinds:
        return HAND_POSES["carbine"]
    return HAND_POSES["axe"]


def _is_rebel(run):
    return str(run.get("race", "")).strip().lower() == "rebels"


def _crouch_slot(run):
    return any(sid == "crouch" for sid, _ in _slot_descriptions(run))


def _crouch_empty(run):
    """True when the sheet carries a crouch cell that must stay blank.

    Crouch is a rebel-only frame.  For every other race the crouch cell is
    present in the grid layout (so the sheet stays aligned) but must be left
    empty.
    """
    return _crouch_slot(run) and not _is_rebel(run)


def _absent_by_design(run):
    """Contract slots absent by design, plus the non-rebel empty crouch cell."""
    absent = dict(run.get("absent_by_design") or {})
    if _crouch_empty(run):
        absent.setdefault("crouch",
                          "crouch is a rebel-only frame; left empty for "
                          "non-rebel races")
    return absent


def _pose_contract(run):
    """Pose rules that apply to every role: hands, legs, crouch."""
    lines = []
    hand = _hand_pose(run)
    if hand:
        lines.append(hand)
    lines.append(LEG_CONTRACT)
    if _crouch_empty(run):
        lines.append(CROUCH_EMPTY_RULE)
    return lines


def _style_of(run):
    """Style-origin name for a run, resolved from the race."""
    return RACE_STYLE.get(str(run.get("race", "")).strip().lower(), "rebel")


def _requirements(run):
    """Background + base requirements, plus equipment/separation when relevant.

    The background rule leads because it is the easiest for a text stage to get
    subtly wrong: the style origins are a dark neutral grey, not near-black, and
    every downstream stage reuses this same measured target.
    """
    reqs = [_bg_phrase(_style_of(run))]
    reqs.extend(REQUIREMENTS)
    if _has_equipment(run):
        reqs.append(EQUIPMENT_SEPARATION)
    reqs.extend(_pose_contract(run))
    return reqs


# ---------------------------------------------------------------------------
# fingerprint tools
# ---------------------------------------------------------------------------

def quantise_16(arr):
    return np.floor(np.clip(arr, 0, 255) / 16).astype(int)


def top_colours(med, q, n=6):
    u, counts = np.unique(q.reshape(-1, 3), axis=0, return_counts=True)
    order = np.argsort(-counts)[:n]
    return [{"rgb": tuple(int(c * 16) for c in u[i]), "weight": int(counts[i])}
            for i in order]


def hsv_of(rgb):
    mx, mn = rgb.max(axis=-1), rgb.min(axis=-1)
    sat = np.zeros_like(mx, float)
    nz = mx > 0
    sat[nz] = (mx - mn)[nz] / np.clip(mx[nz], 1, None)
    return sat


def fingerprint(path):
    raw = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    med = sp.median3(raw)
    lum = sp.luminance(med)
    sat = hsv_of(med)
    q = quantise_16(med)
    top = top_colours(med, q)
    return {
        "size": list(med.shape[:2][::-1]),
        "mean_lum": float(lum.mean()),
        "p99_lum": float(np.percentile(lum, 99)),
        "mean_sat": float(sat.mean()),
        "dark_share": float((lum < 60).mean()),
        "colours_16": int(len(np.unique(q.reshape(-1, 3), axis=0))),
        "top": [{"rgb": list(e["rgb"]), "weight": e["weight"]} for e in top],
    }


def _fingerprint_cache_path(root, path):
    key = _text_sha256(f"{FINGERPRINT_CACHE_VERSION}|"
                       f"{_file_sha256(path)}")
    return root / ".cache" / "fingerprints" / f"{key}.json"


def fingerprint_cached(root, path):
    """``fingerprint`` memoised by file content.

    A review and the following inspect read the same sheet and the same style
    origin, and the profile pass costs ~1.2 s per image, so the numbers are
    reused until the bytes change.
    """
    cache_path = _fingerprint_cache_path(root, path)
    cached = _cache_read(cache_path)
    if isinstance(cached, dict) and cached.get("size"):
        return cached
    fp = fingerprint(path)
    _cache_write(cache_path, fp)
    return fp


def palette_similarity(cand_top, ref_top):
    score = 0.0
    total = 0.0
    for entry in cand_top:
        crgb = np.array(entry["rgb"])
        cw = entry["weight"]
        total += cw
        best = min(((crgb - np.array(r["rgb"])) ** 2).sum() for r in ref_top)
        if best <= 4 * (2.0 ** 2):
            score += cw
    return score / max(1.0, total)


def style_score(cand, ref, prof):
    s = 0.0
    s += max(0.0, 1.0 - abs(cand["mean_lum"] - prof["ml"]) / TOL["lum"]) * 0.30
    s += max(0.0, 1.0 - abs(cand["mean_sat"] - prof["ms"]) / TOL["sat"]) * 0.30
    s += max(0.0, 1.0 - abs(cand["dark_share"] - prof["dark"]) / TOL["dark"]) * 0.20
    s += max(0.0, palette_similarity(cand["top"], ref["top"])) * 0.20
    return s


# ---------------------------------------------------------------------------
# see - ascii preview of any style image or sheet
# ---------------------------------------------------------------------------

RAMP = " .:-=+*#%@"


def ascii_art(path, width=64):
    im = Image.open(path).convert("L")
    w, h = im.size
    hi = max(1, round(h * width / w))
    im = im.resize((width, hi), Image.LANCZOS)
    a = np.asarray(im)
    a = (a - a.min()) / max(1e-6, a.max() - a.min())
    idx = (a * (len(RAMP) - 1) + 0.5).astype(int)
    return "\n".join("".join(RAMP[v] for v in row) for row in idx)


def cmd_see(root, *args, vision=False):
    if not args:
        raise SystemExit("usage: see <race> [role] | see <image-path>")
    if len(args) == 2:
        race, role = args
        if race in RACE_STYLE:
            style = root / "refs" / "style origins" / f"{RACE_STYLE[race]}.jpg"
            if style.is_file():
                print(f"== style origin: {style.relative_to(root)} ==")
                _see_image(style, root, vision)
            for name in (f"{role}_sheet.jpg", f"{role}_sheet.png"):
                candidates = [
                    root / "refs" / race / role / name,
                    root / "refs" / race / name,
                ]
                for p in candidates:
                    if p.is_file():
                        print(f"== example sheet: {p.relative_to(root)} ==")
                        _see_image(p, root, vision)
                        return
            raise SystemExit(f"no sheet found for {race}/{role}")
        raise SystemExit(f"unknown race {race!r}")
    arg = Path(args[0]).expanduser().resolve()
    if not arg.is_file():
        if args[0] in RACE_STYLE:
            arg = root / "refs" / "style origins" / f"{RACE_STYLE[args[0]]}.jpg"
        elif (root / "refs" / "style origins" / f"{args[0]}.jpg").is_file():
            arg = root / "refs" / "style origins" / f"{args[0]}.jpg"
        else:
            raise SystemExit(f"not a file and not a style name: {args[0]}")
    _see_image(arg, root, vision)
    return 0


def _see_image(path, root, vision=False):
    print(f"  {path}  {img_size(path)}")
    fp = fingerprint(path)
    print(f"  size       : {fp['size'][0]}x{fp['size'][1]}")
    print(f"  mean_lum   : {fp['mean_lum']:.1f}   p99 {fp['p99_lum']:.0f}")
    print(f"  mean_sat   : {fp['mean_sat']:.3f}")
    print(f"  dark_share : {fp['dark_share']*100:.1f}%   colours_16 {fp['colours_16']}")
    top = ", ".join(
        f"#{e['rgb'][0]:02x}{e['rgb'][1]:02x}{e['rgb'][2]:02x}({e['weight']})"
        for e in fp["top"])
    print(f"  top palette: {top}")
    if vision:
        print("  vision     : " + _vision_ask(root, path))
        print()
        return
    # ASCII is a terminal convenience for humans only; the reviewer and the
    # vision LLM always receive the real raster, never this dump.
    print(ascii_art(path))
    print()


def _vision_ask(root, path, question=None):
    """One-shot vision question about a single image (diagnostic path)."""
    cfg = _llm_cfg(root)
    if not cfg["api_key"]:
        return "skipped (LLM_API_KEY not set)"
    q = question or (
        "Describe this image for a sprite-pipeline reviewer in 4 short lines: "
        "is it a grid of isolated figures, what is the background, how many "
        "dominant colours, and does it read as clean pixel art?")
    payload = _reasoning_fields(cfg, {
        "temperature": 0,
        "max_tokens": min(2048, int(cfg["token_ceiling"])),
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": q},
            {"type": "image_url", "image_url": {
                "url": _payload_img(path, cfg)}}]}],
    }, _payload_model(cfg))
    try:
        resp = _post_chat(cfg, payload)
    except SystemExit as exc:
        return f"error: {exc}"
    except Exception as exc:
        return f"error: {type(exc).__name__}: {exc}"
    msg = (resp.get("choices") or [{}])[0].get("message") or {}
    text = (msg.get("content") or "").strip()
    return " ".join(text.split()) or "(empty reply)"


# ---------------------------------------------------------------------------
# vision reviewer - the model looks at the real rasters, never an ASCII dump
# ---------------------------------------------------------------------------

def _toml_table(path, table):
    try:
        import tomllib
    except ModuleNotFoundError:  # pragma: no cover - py<3.11
        return {}
    try:
        with open(path, "rb") as fh:
            return tomllib.load(fh).get(table) or {}
    except Exception:
        return {}


def _llm_cfg(root):
    """[llm] from config.toml (project root or its parent), env wins."""
    cfg = dict(VISION_DEFAULTS)
    for path in (root / "config.toml", root.parent / "config.toml"):
        if path.is_file():
            table = _toml_table(path, "llm")
            if table:
                if table.get("model"):
                    cfg["model"] = str(table["model"])
                if table.get("base_url"):
                    cfg["base_url"] = str(table["base_url"])
                if table.get("timeout"):
                    cfg["timeout"] = int(table["timeout"])
                if table.get("max_output_tokens"):
                    # The provider's own ceiling, not the per-call budget.
                    cfg["token_ceiling"] = min(int(table["max_output_tokens"]),
                                               cfg["token_ceiling"])
                if table.get("fast_model"):
                    cfg["fast_model"] = str(table["fast_model"])
                if table.get("reasoning_effort"):
                    cfg["reasoning_effort"] = str(table["reasoning_effort"])
                if table.get("vision_deadline"):
                    cfg["deadline"] = int(table["vision_deadline"])
                if table.get("image_quality") is not None:
                    cfg["image_quality"] = int(table["image_quality"])
    cfg["model"] = os.environ.get("VISION_MODEL", cfg["model"])
    cfg["fast_model"] = os.environ.get("VISION_FAST_MODEL",
                                       cfg["fast_model"])
    cfg["reasoning_effort"] = os.environ.get(
        "VISION_REASONING_EFFORT", cfg["reasoning_effort"])
    cfg["base_url"] = os.environ.get("VISION_BASE_URL", cfg["base_url"])
    cfg["max_side"] = int(os.environ.get("VISION_MAX_SIDE", cfg["max_side"]))
    cfg["image_quality"] = int(os.environ.get(
        "VISION_IMAGE_QUALITY", cfg["image_quality"]))
    cfg["deadline"] = int(os.environ.get("VISION_DEADLINE", cfg["deadline"]))
    cfg["api_key"] = os.environ.get("LLM_API_KEY", "")
    cfg["token_ceiling"] = int(os.environ.get(
        "VISION_TOKEN_CEILING", cfg["token_ceiling"]))
    # max_output_tokens is the provider's hard ceiling, not the per-call
    # budget: never let it shrink the vision budget below a usable minimum.
    cfg["max_tokens"] = int(os.environ.get(
        "VISION_MAX_TOKENS", min(cfg["max_tokens"], cfg["token_ceiling"])))
    # The gateway resolves bare ids; a litellm-style "openai/" prefix 404s.
    for key in ("model", "fast_model"):
        if cfg[key].startswith("openai/"):
            cfg[key] = cfg[key].split("/", 1)[-1]
    return cfg


# ---------------------------------------------------------------------------
# vision capability gate
# ---------------------------------------------------------------------------
# The sheet flow is image-in / image-out: the reviewer LLM must *see* the
# generated raster to judge style and detect missing parts.  A blind model
# cannot do that, so every stage that relies on vision runs this preflight and
# stops hard (with an actionable message) when the configured LLM cannot read
# images.  The probe is cached per process and on disk for 24h so a
# multi-stage run pays for it once.
_VISION_GATE = {}


def _vision_unavailable_msg(reason, cfg=None):
    model = (cfg or {}).get("model") or "the reviewer LLM"
    return (
        "STOP: the sheet flow needs a vision-capable LLM, but "
        f"{model} cannot see images.\n"
        f"  reason: {reason}\n"
        "Every generated sheet is judged against the style origin and the "
        "per-part contract by looking at the pixels; without vision the "
        "reviewer cannot check style or detect missing parts, so the flow "
        "stops instead of accepting a sheet blind.\n"
        "Fix one of:\n"
        "  - set LLM_API_KEY and point [llm] in config.toml at a vision model "
        "(e.g. openai/gpt-4o), or\n"
        "  - export VISION_MODEL=<vision-capable model>.\n"
        "To run the programmatic checks alone (no visual verdict), pass "
        "--no-vision explicitly.")


def _vision_probe_image():
    """Render a random 4-char code on a plain canvas; returns (code, data_url)."""
    code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789")
                   for _ in range(4))
    img = Image.new("RGB", (480, 200), (250, 250, 250))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=120)
    except TypeError:  # pragma: no cover - very old Pillow
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), code, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((480 - w) / 2 - bbox[0], (200 - h) / 2 - bbox[1]), code,
              fill=(10, 10, 10), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return code, ("data:image/png;base64,"
                  + base64.b64encode(buf.getvalue()).decode())


def _vision_probe(cfg):
    """Ask the model to read a probe image; (ok, reason). A blind model fails."""
    code, url = _vision_probe_image()
    payload = {
        "model": cfg["model"],
        "temperature": 0,
        "max_tokens": min(512, int(cfg.get("token_ceiling", 512))),
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": "Read the 4 characters in this image and "
                                     "reply with ONLY those 4 characters."},
            {"type": "image_url", "image_url": {"url": url}}]}],
    }
    try:
        resp = _post_chat(cfg, payload)
    except SystemExit as exc:
        return False, str(exc)
    except Exception as exc:  # network/timeout/JSON
        return False, f"{type(exc).__name__}: {exc}"
    msg = (resp.get("choices") or [{}])[0].get("message") or {}
    text = ((msg.get("content") or "") + " "
            + (msg.get("reasoning_content") or "")).upper()
    if code in text:
        return True, "ok"
    reply = (msg.get("content") or "").strip()
    return False, (f"model could not read the probe code "
                   f"(reply: {reply[:60]!r})")


def _probe_cache_path(root, cfg):
    key = _text_sha256(f"{cfg.get('base_url', '')}|{cfg.get('model', '')}")
    return root / ".cache" / "vision_probe" / f"{key}.json"


def _require_vision(root, cfg=None):
    """Hard gate: stop immediately if the LLM cannot actually see images."""
    if _VISION_GATE.get("ok"):
        return cfg or _llm_cfg(root)
    cfg = cfg or _llm_cfg(root)
    if not cfg.get("api_key"):
        raise SystemExit(_vision_unavailable_msg("LLM_API_KEY is not set", cfg))
    cache_path = _probe_cache_path(root, cfg)
    cached = _cache_read(cache_path)
    if cached and cached.get("ok") and \
            time.time() - cached.get("at", 0) < PROBE_TTL:
        _VISION_GATE.update(ok=True, reason="cached", model=cfg.get("model"))
        return cfg
    ok, reason = _vision_probe(cfg)
    _VISION_GATE.update(ok=ok, reason=reason, model=cfg.get("model"))
    if ok:
        _cache_write(cache_path, {"ok": True, "at": time.time(),
                                  "model": cfg.get("model")})
    if not ok:
        raise SystemExit(_vision_unavailable_msg(reason, cfg))
    return cfg


def _image_data_url(path, max_side, quality=0):
    """Downscale to max_side and inline the raster as a data URL.

    With ``quality`` > 0 the payload is JPEG at that quality, which shrinks
    the request size and latency; 0 keeps a lossless PNG.
    """
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    if quality and quality > 0:
        im.save(buf, format="JPEG", quality=int(quality), optimize=True)
        mime = "image/jpeg"
    else:
        im.save(buf, format="PNG")
        mime = "image/png"
    return f"data:{mime};base64," + base64.b64encode(buf.getvalue()).decode()


def _reasoning_fields(cfg, payload, model):
    """Attach provider-specific reasoning controls when configured."""
    payload = dict(payload, model=model)
    effort = str(cfg.get("reasoning_effort") or "").strip()
    if effort:
        payload["reasoning_effort"] = effort
    return payload


def _payload_model(cfg):
    return cfg.get("fast_model") or cfg["model"]


def _payload_img(path, cfg):
    return _image_data_url(path, cfg["max_side"], cfg.get("image_quality", 0))


def _slot_descriptions(run):
    """Per-slot (id, class) pairs in reading order, for prompts and gates."""
    return [(s["id"], s.get("class", "body"))
            for band in _slot_list(run) for s in band["slots"]]


def _vision_prompt(run, style_name, brief=None, compact=False):
    rows = _slot_list(run)
    grid = "; ".join(
        f"{b['y'][0]:.2f}-{b['y'][1]:.2f}: "
        + ", ".join(f"{s['id']}<{s['class']}>" for s in b["slots"])
        for b in rows)
    all_slots = [sid for sid, _ in _slot_descriptions(run)]
    slot_json = ", ".join(f'"{s}": true|false' for s in all_slots)
    cw_, ch_ = run["canvas"]["body"]
    dw_, dh_ = run["canvas"]["dead"]
    brief_block = ""
    if brief and not compact:
        brief_block = ("\nArt brief the model was given (what each part should "
                       "depict):\n" + str(brief).strip() + "\n")
    if compact:
        # Same judgement, a fraction of the answer.  Used as the last retry so
        # a reasoning model cannot spend its whole budget thinking about a
        # long per-slot schema and never reach the JSON.
        judge = (
            f"Judge: {_bg_phrase(style_name)}; one isolated figure per cell; "
            "side view; hard 1px outline; posterised flat tones ~5 colours; "
            "no cast shadows; no anti-aliasing; style matches image 2; ")
        if _has_equipment(run):
            judge += ("body and corpse cells bare-headed with empty hands (a "
                      "weapon or helmet painted into a body pose is a defect); ")
        else:
            judge += "correct role silhouette in every cell; "
        hand = _hand_pose(run)
        if hand:
            judge += hand.replace("\n", " ") + " "
        judge += LEG_CONTRACT.replace("\n", " ") + " "
        if _crouch_empty(run):
            judge += CROUCH_EMPTY_RULE.replace("\n", " ") + " "
        judge += "\n"
        return (
            "Strict pixel-art reviewer. Image 1 = candidate sheet, "
            "image 2 = style origin, image 3 = grid layout.\n"
            f"Target: {run['race']} {run['role']}, 1024x1024.\n"
            f"Bands top to bottom: {grid}\n"
            + judge +
            "List ONLY the slot ids that are missing, wrong, or in the wrong "
            "cell. Do not restate the slots that are fine.\n"
            "Reply with JSON on one line, nothing else:\n"
            '{"verdict":"PASS|WARN|FAIL","style_match":0.0,"is_grid":true,'
            '"missing":["slot_id"],"problems":["short phrase"],"fix":["short '
            'phrase"]}'
        )
    return (
        "You are a strict art reviewer for a side-view pixel-art platformer. "
        "The images attached are, in order: (1) the candidate sprite sheet "
        "the text-to-image model just painted, (2) the style origin it must "
        "match, (3) the grid layout it was asked to paint.\n\n"
        f"Target: {run['race']} {run['role']} sheet, one 1024x1024 image.\n"
        f"Expected bands (top to bottom): {grid}\n"
        f"Standing body cells fit {cw_}x{ch_}px; corpse cells fit "
        f"{dw_}x{dh_}px lying down. Equipment: "
        f"{run.get('equipment', 'helmet+item')}.\n"
        f"Pose contract: {run.get('anchor_rule', 'n/a')}\n"
        + "\n".join(f"Pose rule: {p}" for p in _pose_contract(run)) + "\n"
        f"{brief_block}\n"
        "Judge ONLY what you can see in image 1 against image 2 and image 3:\n"
        + "\n".join(f"- {r}" for r in _requirements(run)) +
        "\n\nFor EACH slot below, report whether a distinct, correctly placed "
        "part for that slot is actually visible in image 1 (true) or missing / "
        "wrong / in the wrong cell (false). Slots: "
        f"{', '.join(all_slots)}.\n\n"
        "Think briefly: this is a pass/fail read of eleven cells, not a "
        "design critique. Then answer with JSON only, no prose, no code "
        "fences:\n"
        '{"verdict": "PASS|WARN|FAIL", "style_match": 0.0, '
        '"is_grid": true, "slots": {' + slot_json + '}, '
        '"problems": ["..."], "fix": ["..."]}\n'
        "verdict PASS = shippable as-is, WARN = usable but flawed, "
        "FAIL = unusable grid/art. problems and fix are short concrete "
        "phrases, at most 6 each."
    )


def _json_from_text(text):
    """Pull the first JSON object out of a model reply."""
    if not text:
        return None
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    lo, hi = t.find("{"), t.rfind("}")
    if lo < 0 or hi <= lo:
        return None
    try:
        obj = json.loads(t[lo:hi + 1])
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def _post_chat(cfg, payload):
    req = urllib.request.Request(
        cfg["base_url"].rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + cfg["api_key"],
                 "Content-Type": "application/json",
                 "User-Agent": "ai-sprite-flow/0.1"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=int(cfg["timeout"])) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        # Some gateways reject a vendor-prefixed id but accept the bare one.
        if exc.code == 404 and "/" in cfg["model"]:
            cfg = dict(cfg, model=cfg["model"].split("/", 1)[-1])
            return _post_chat(cfg, dict(payload, model=cfg["model"]))
        raise SystemExit(f"vision endpoint HTTP {exc.code}: {body[:400]}")


def _vision_cache_path(root, race, role, key):
    return (root / "refs" / "incoming" / race / role / ".cache" / "vision"
            / f"{key}.json")


def _vision_cache_key(run, sheet, style_path, layout_path, brief, cfg):
    contract = json.dumps({
        "race": run.get("race"), "role": run.get("role"),
        "rows": _slot_list(run), "canvas": run.get("canvas"),
        "frames": run.get("frames"), "equipment": run.get("equipment"),
        "combos": run.get("combos"), "anchor_rule": run.get("anchor_rule"),
        "absent_by_design": run.get("absent_by_design"),
    }, sort_keys=True)
    files = {"sheet": _file_sha256(sheet)}
    if style_path and Path(style_path).is_file():
        files["style"] = _file_sha256(style_path)
    if layout_path and Path(layout_path).is_file():
        files["layout"] = _file_sha256(layout_path)
    return _text_sha256(json.dumps({
        "version": VISION_CACHE_VERSION, "files": files, "contract": contract,
        "brief": brief or "", "model": _payload_model(cfg),
        "max_side": cfg.get("max_side"), "quality": cfg.get("image_quality"),
        "reasoning_effort": cfg.get("reasoning_effort"),
    }, sort_keys=True))


def vision_review(root, run, sheet, style_path, layout_path, brief=None,
                  cfg=None, use_cache=True):
    """Ask a vision LLM to judge the candidate sheet from the actual pixels.

    Returns a dict with ``status`` in {ok, skipped, error}.  The programmatic
    reviewer stays the hard gate; this pass adds the "did it look right" check
    that a blind text-to-image model cannot do for itself.
    """
    cfg = cfg or _llm_cfg(root)
    if not cfg["api_key"]:
        return {"status": "skipped",
                "reason": "LLM_API_KEY not set; vision pass skipped"}, cfg
    race = str(run.get("race", ""))
    role = str(run.get("role", ""))
    cache_file = None
    if use_cache and race and role:
        key = _vision_cache_key(run, sheet, style_path, layout_path, brief, cfg)
        cache_file = _vision_cache_path(root, race, role, key)
        cached = _cache_read(cache_file)
        if cached and cached.get("status") == "ok":
            cached = dict(cached, cached=True)
            cached["elapsed_s"] = cached.get("elapsed_s", 0)
            return cached, cfg
    parts = [{"type": "text", "text": ""}]
    for label, path in (("candidate sheet", sheet),
                        ("style origin", style_path),
                        ("layout grid", layout_path)):
        if path and Path(path).is_file():
            parts.append({"type": "text", "text": f"image: {label}"})
            parts.append({"type": "image_url", "image_url": {
                "url": _payload_img(path, cfg)}})
    started = time.time()
    run_id = secrets.token_hex(3)
    rungs = []
    resp = None
    model = _payload_model(cfg)
    # Ladder: compact prompt with a bounded budget (it is the fastest and
    # usually completes in one short answer), then the same compact prompt with
    # a bigger budget for a truncated reply, then the full prompt.  The full
    # prompt is the expensive rung (measured 142s for 1959 tokens), so it is
    # kept as the last resort for a reply that is not JSON at all.
    plan = [(True, min(2048, int(cfg["max_tokens"]))),
            (True, min(4096, int(cfg["max_tokens"]))),
            (False, int(cfg["max_tokens"]))]
    deadline = float(cfg.get("deadline") or 0)
    for compact, budget in plan:
        remaining = None
        if deadline:
            remaining = deadline - (time.time() - started)
            if remaining < 10:
                break
        text_prompt = _vision_prompt(run, style_path.stem, brief=brief,
                                     compact=compact)
        msg_parts = [{"type": "text", "text": text_prompt}] + parts[1:]
        payload = _reasoning_fields(cfg, {
            "temperature": 0,
            "max_tokens": budget,
            "messages": [{"role": "user", "content": msg_parts}],
        }, model)
        call_cfg = cfg if remaining is None else dict(
            cfg, timeout=max(10, min(int(cfg["timeout"]), int(remaining))))
        rung_started = time.time()
        try:
            resp = _post_chat(call_cfg, payload)
        except SystemExit as exc:
            return {"status": "error", "reason": str(exc),
                    "rungs": rungs}, cfg
        except Exception as exc:  # network/timeout/JSON
            reason = f"{type(exc).__name__}: {exc}"
            status = "timeout" if "timed out" in reason.lower() else "error"
            return {"status": status, "reason": reason, "rungs": rungs}, cfg
        choice = (resp.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        parsed = bool(_json_from_text(msg.get("content") or "")
                      or _json_from_text(msg.get("reasoning_content") or ""))
        rungs.append({"compact": compact, "budget": budget,
                      "elapsed_s": round(time.time() - rung_started, 1),
                      "finish_reason": choice.get("finish_reason"),
                      "usage": resp.get("usage", {}), "parsed": parsed})
        if parsed:
            break
        # Empty / non-JSON: escalate to the next rung of the ladder.
        continue
    if resp is None:
        return {"status": "timeout",
                "reason": f"vision deadline of {deadline:.0f}s reached before "
                          f"a JSON answer",
                "elapsed_s": round(time.time() - started, 1),
                "rungs": rungs}, cfg
    choice = (resp.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    obj = (_json_from_text(msg.get("content") or "")
           or _json_from_text(msg.get("reasoning_content") or ""))
    out = {
        "status": "ok" if obj else "error",
        "model": _payload_model(cfg),
        "run_id": run_id,
        "elapsed_s": round(time.time() - started, 1),
        "finish_reason": choice.get("finish_reason"),
        "usage": resp.get("usage", {}),
        "rungs": rungs,
        "cached": False,
    }
    if obj is None:
        out["reason"] = (
            "model reply was not JSON"
            + (" (truncated by max_tokens)" if
               choice.get("finish_reason") == "length" else ""))
        raw = (msg.get("content") or msg.get("reasoning_content") or "")
        out["raw"] = raw[:1500]
        return out, cfg
    verdict = str(obj.get("verdict", "")).upper()
    raw_slots = obj.get("slots") if isinstance(obj.get("slots"), dict) else {}
    slots = {str(k): bool(v) for k, v in raw_slots.items()}
    # The compact prompt asks for the inverse map (only the bad slots); fold it
    # into the same {slot: present} shape the presence gate reads.
    if not slots and isinstance(obj.get("missing"), list):
        bad = {str(s) for s in obj["missing"]}
        slots = {sid: (sid not in bad)
                 for sid, _ in _slot_descriptions(run)}
    out.update(
        verdict=verdict if verdict in ("PASS", "WARN", "FAIL") else "WARN",
        style_match=obj.get("style_match"),
        is_grid=obj.get("is_grid"),
        slots=slots,
        problems=[str(p) for p in (obj.get("problems") or [])][:8],
        fix=[str(p) for p in (obj.get("fix") or [])][:8],
    )
    if cache_file is not None:
        _cache_write(cache_file, out)
    return out, cfg


def _presence_gate(run, vis, bound=None):
    """Compare the LLM's per-slot presence map against the run contract.

    Presence is a pixel fact, so the structural binder is the arbiter of what
    actually exists: a slot the binder segmented and downscaled (``bound``)
    is present no matter what the vision model says.  The vision model still
    drives the verdict, but its "missing" only hard-FAILs a slot the binder
    also could not find -- a vision false negative on a demonstrably present
    part is a soft WARN, not a rejection.

    Returns (missing, soft_missing, unexpected, absent_ok): the required slots
    that are absent by both reads, the ones the model called missing but the
    binder found, the slot ids the model named that are not in the contract,
    and the contract slots absent by design (never counted as missing).
    A slot the model did not mention at all is treated as present.
    """
    absent_by_design = set(_absent_by_design(run))
    expected = [sid for sid, _ in _slot_descriptions(run)]
    reported = vis.get("slots") or {}
    bound = set(bound or ())
    called_missing = [s for s in expected
                      if s not in absent_by_design and reported.get(s) is False]
    missing = [s for s in called_missing if s not in bound]
    soft_missing = [s for s in called_missing if s in bound]
    unexpected = [s for s in reported if s not in expected]
    return missing, soft_missing, unexpected, sorted(absent_by_design)


def _combine_verdict(programmatic, vision):
    """Vision is advisory: it can downgrade, never upgrade the hard gate."""
    if programmatic == "FAIL":
        return "FAIL"
    if vision and vision.get("status") == "ok" and vision["verdict"] != "PASS":
        return "WARN"
    return programmatic


# ---------------------------------------------------------------------------
# structural review (reuses the pipeline's own stages)
# ---------------------------------------------------------------------------

def structural_review(run, sheet):
    rep = []
    seg = sp.segment_sheet(sheet, int(run["min_area"]))
    sp.note(rep, "segment", "sheet", "objects",
            len(seg["objs"]), "WARN" if len(seg["objs"]) == 0 else "PASS")
    if not seg["objs"]:
        return rep, seg, {}, {}
    lum_full = sp.luminance(seg["med"])
    if run.get("hand_edited"):
        sp.note(rep, "shadow", "sheet", "stage skipped", "hand_edited: true",
                "PASS")
    else:
        for o in seg["objs"]:
            clean, rows = sp.strip_shadow(
                rep, o["mask"], lum_full, seg["bg_lum"],
                f"({o['x0']},{o['y0']})", True)
            o["mask"] = clean
            x0, y0, x1, y1 = sp.bbox(clean)
            o.update(x0=x0, y0=y0, x1=x1, y1=y1,
                     w=x1 - x0 + 1, h=y1 - y0 + 1)
    seg["objs"] = sp.merge_near(rep, seg["objs"])
    asg = sp.bind(rep, run, seg)
    for frame in run["frames"]:
        if frame not in asg:
            sp.note(rep, "segment", frame, "expected frame", "absent from sheet",
                    "TODO")
    try:
        parts = sp.downscale_parts(rep, run, seg, asg)
    except SystemExit as exc:
        sp.note(rep, "scale", "sheet", "body parts", "none bound", "FAIL",
                "no body frames bound to the sheet; the output is not a grid "
                "the pipeline can consume")
        return rep, seg, asg, {}
    for frame in run["frames"]:
        if sp.part_for(parts, frame) is None:
            sp.note(rep, "scale", frame, "body part", "missing", "FAIL")
    return rep, seg, asg, parts


STRUCTURAL_CACHE_VERSION = "v1"


def _structural_cache_path(root, race, role, run, sheet):
    contract = json.dumps(run, sort_keys=True, default=str)
    key = _text_sha256(json.dumps({
        "version": STRUCTURAL_CACHE_VERSION,
        "sheet": _file_sha256(sheet),
        "contract": contract,
    }, sort_keys=True))
    base = root / "refs" / "incoming" / race / role / ".cache" / "structural"
    return base / f"{key}.json"


def structural_bound(root, race, role, run, sheet):
    """Structural pass + bound slot ids, cached by sheet + full contract.

    ``review`` and ``inspect`` both need the binder (presence is a pixel fact),
    so a second command on the same raster would repeat the whole
    segment/downscale pass.  Only what the gates read is persisted: the report
    rows, the bound slot ids, and the roughness preview.
    Returns ``(rep, bound, rough_path, from_cache)``.
    """
    path = _structural_cache_path(root, race, role, run, sheet)
    rough_cache = path.with_suffix(".rough.png") if path else None
    cached = _cache_read(path) if path else None
    if cached and isinstance(cached.get("rep"), list) \
            and isinstance(cached.get("bound"), list):
        return ([dict(r) for r in cached["rep"]], list(cached["bound"]),
                rough_cache if rough_cache and rough_cache.is_file() else None,
                True)
    rep, seg, _asg, parts = structural_review(run, sheet)
    bound = sorted(parts)
    rough_path = None
    rough = sp.luminance(seg["med"]) if seg.get("med") is not None else None
    if rough is not None:
        rough = np.clip(rough, 0, 255).astype(np.uint8)
        rough_path = path.with_suffix(".rough.png") if path else None
        if rough_path:
            rough_path.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(rough, "L").save(rough_path)
    if path:
        _cache_write(path, {"rep": rep, "bound": bound})
    return rep, bound, rough_path, False


# ---------------------------------------------------------------------------
# builder
# ---------------------------------------------------------------------------

def _slot_list(run):
    rows = []
    for band in run["rows"]:
        ylo, yhi = band["y"]
        row = {
            "y": [ylo, yhi],
            "slots": [{"id": s["id"], "class": s.get("class",
                                                     "body")}
                      for s in band["slots"]],
        }
        # Carry the band's binding rules into the bundle: without group_by the
        # layout picture claims one row of N columns, but the sheet really has
        # helmets stacked over items and the model paints the wrong grid.
        for key in ("group_by", "split"):
            if band.get(key):
                row[key] = band[key]
        rows.append(row)
    return rows


def band_subrows(band):
    """Split a band into the visual sub-rows the sheet actually has.

    Returns a list of slot lists, top sub-row first, or None when the band is a
    plain single row.  A ``group_by: aspect`` band holds the compact (tall-ish)
    helmets on an upper sub-row and the wide items on a lower one, which is how
    every gold equipment band is laid out.
    """
    if band.get("group_by") != "aspect":
        return None
    slots = band["slots"]
    def wide(s):
        # The pixel size is unknown before the sheet is painted; the class is
        # the reliable signal the contract already carries.
        return s.get("class") == "item"
    top = [s for s in slots if not wide(s)]
    bot = [s for s in slots if wide(s)]
    if not top or not bot:
        return None
    return [top, bot]


def _band_grid_text(band):
    """One-line description of a band for prompts, honouring sub-rows."""
    ids = lambda xs: ", ".join(s["id"] if isinstance(s, dict) else s for s in xs)
    subs = band_subrows(band)
    if not subs:
        return ids(band["slots"])
    names = ["upper sub-row", "lower sub-row"]
    return "; ".join(f"{names[i] if i < len(names) else f'sub-row {i + 1}'} "
                     f"(left to right): {ids(sub)}"
                     for i, sub in enumerate(subs))


def _slot_ids(rows):
    return [s["id"] for band in rows for s in band["slots"]]


# ---------------------------------------------------------------------------
# bundle loader - turn a request bundle into a run dict for review/handoff
# ---------------------------------------------------------------------------

def _from_bundle(root, race, role):
    """Rebuild a run dict from refs/incoming/<race>/<role>/request.json.

    Returns None if no bundle exists.  The bundle carries the layout the
    model was asked to paint, so a brand-new race/role can be reviewed and
    handed off before any run.yaml is written by hand.
    """
    bundle = root / "refs" / "incoming" / race / role / "request.json"
    if not bundle.is_file():
        return None
    req = json.loads(bundle.read_text())
    layout = req.get("layout") or {}
    canvas = dict(sp.default_canvas(role), **(layout.get("canvas") or {}))
    run = dict(
        race=race,
        role=role,
        sheet=req.get("sheet") or f"{role}_sheet.jpg",
        hand_edited=False,
        accent_hues=[330, 15],
        min_area=sp.MIN_AREA,
        canvas=canvas,
        rows=layout.get("rows", []),
        frames=layout.get("frames", []),
        equipment=layout.get("equipment", "helmet+item"),
        combos=layout.get("combos", []),
        item_kind={}, item_labels={}, item_role={},
        item_h_frac=0.30, item_max_w=36,
        helmet_h_frac=0.30, helmet_max_w=26,
        orientation={}, frame_ms=120, gif_scale=4,
        corpse_item=True, absent_by_design={},
    )
    return run


def _load_run(root, race, role, sheet_name):
    """Prefer the real run.yaml; fall back to the bundle; else bootstrap.

    A brand-new race/role has neither a run.yaml nor a bundle yet.  ``brief``
    runs before ``requests`` in ``cmd_run``, so this must be able to materialise
    the role layout itself: ``sp.load_run`` bootstraps a known role from the
    checked-in ``refs/rebels/<role>/run.yaml`` template.  A role with no
    template stays a loud hard stop (it must never guess a layout).
    """
    path = sp.run_path(root, race, role)
    if path.is_file():
        run = sp.load_run(root, race, role, sheet_name)
        return run, "run.yaml"
    run = _from_bundle(root, race, role)
    if run is None:
        # No run.yaml, no bundle: bootstrap the role template (writes run.yaml).
        run = sp.load_run(root, race, role, sheet_name)
        if sheet_name:
            run["_sheet_arg"] = sheet_name
        return run, "run.yaml (bootstrapped)"
    if sheet_name:
        run["_sheet_arg"] = sheet_name
    return run, "request bundle"


def _aspect(im):
    """Aspect ratio (w/h) of a PIL image, rounded to 2 decimals."""
    w, h = im.size
    return round(w / h, 2)


def _newest_response(root, race, role):
    """Newest generated candidate sheet under refs/incoming/<race>/<role>/.

    Only ``response.*`` files count.  The same directory also holds the
    request bundle inputs (style_reference.jpg, reference.png, layout.png and
    the copied example <role>_sheet.*); ``cmd_requests`` refreshes those with
    a newer mtime than response.png, so scanning "any image, newest wins"
    would hand the reviewer the composite reference instead of the model
    output.
    """
    d = root / "refs" / "incoming" / race / role
    if not d.is_dir():
        return None
    exts = (".png", ".jpg", ".jpeg", ".webp")
    imgs = [p for p in d.iterdir()
            if p.is_file() and p.stem.lower() == "response"
            and p.suffix.lower() in exts]
    return max(imgs, key=lambda p: p.stat().st_mtime) if imgs else None


def pick_example(race, run, root):
    role = run["role"]
    for name in (f"{role}_sheet.jpg", f"{role}_sheet.png"):
        p = root / "refs" / race / name
        if p.is_file():
            return p
    for name in (f"{role}_sheet.jpg", f"{role}_sheet.png"):
        p = root / "refs" / "rebels" / name
        if p.is_file():
            return p
    return None


def build_reference_png(root, race, style_path, example_path, run, dest):
    imgs = []
    if example_path:
        ex = Image.open(example_path).convert("RGB")
        ex.thumbnail((640, 640))
        imgs.append(ex)
    st = Image.open(style_path).convert("RGB")
    st.thumbnail((640, 640))
    imgs.append(st)
    width = sum(i.width for i in imgs) + 12 * (len(imgs) + 1)
    height = max(i.height for i in imgs) + 30
    canvas = Image.new("RGB", (width, height), (10, 10, 10))
    x = 12
    for i, im in enumerate(imgs):
        canvas.paste(im, (x, 22))
        lbl = "example sheet" if (example_path and i == 0) else "style origin"
        d = ImageDraw.Draw(canvas)
        d.text((x, 4), lbl, fill=(200, 200, 200))
        x += im.width + 12
    canvas.save(dest)


def build_layout_png(run, dest):
    img_w, img_h = 1024, 1024
    # The guide canvas is painted in the same neutral grey as the style origin,
    # so the layout reference does not teach the model a near-black backdrop it
    # will then be penalised for.
    bg = _bg_spec(_style_of(run))[0]
    img = Image.new("RGB", (img_w, img_h), bg)
    dr = ImageDraw.Draw(img)
    for band in run["rows"]:
        ylo, yhi = band["y"]
        y0 = int(ylo * img_h)
        y1 = int(yhi * img_h) if yhi < 1.0 else img_h - 1
        dr.rectangle([0, y0, img_w - 1, y1], outline=(60, 60, 80), width=2)
        subs = band_subrows(band)
        # A stacked band (helmets over items) is drawn as two stacked sub-rows
        # so the reference picture matches the sheet the model must paint.
        grid = subs if subs else [band["slots"]]
        span = (y1 - y0) / max(1, len(grid))
        for r, sub in enumerate(grid):
            sy0 = int(y0 + span * r)
            sy1 = int(y0 + span * (r + 1)) - 1
            n = len(sub)
            for k, s in enumerate(sub):
                x0 = int(img_w * k / max(1, n))
                x1 = int(img_w * (k + 1) / max(1, n)) - 1
                dr.rectangle([x0, sy0, x1, sy1], outline=(90, 90, 120),
                             width=1)
                dr.text((x0 + 6, sy0 + 6), s["id"], fill=(220, 220, 220))
                cls = s["class"]
                dr.text((x0 + 6, sy0 + 22), f"<{cls}>", fill=(160, 160, 160))
    dr.text((8, img_h - 26), f"{run['race']}/{run['role']} layout",
            fill=(120, 120, 120))
    img.save(dest)


def build_prompt(run, style_name, example_sheet, rows, note=None, brief=None):
    lines = []
    race, role = run["race"], run["role"]
    lines.append(f"Create a {race} {role} enemy sprite sheet.")
    lines.append(
        f"Style: the enclosed style origin ({style_name}.jpg). Match its "
        f"colours, tone and figure language; do not copy the example sheet's "
        f"art.")
    if brief:
        lines.append("")
        lines.append("Art brief (per-part description; follow it):")
        for line in str(brief).strip().splitlines():
            lines.append("  " + line)
    if example_sheet:
        lines.append(
            "Grid format: copy the enclosed example sheet's cell layout and "
            "background treatment.")
    lines.append("")
    lines.append("Each band of the sheet is horizontal, top to bottom:")
    for band in rows:
        lo, hi = band["y"]
        lines.append(f"  rows {lo:.2f}-{hi:.2f}: {_band_grid_text(band)}")
    cw_, ch_ = run["canvas"]["body"]
    dw_, dh_ = run["canvas"]["dead"]
    lines.append("")
    lines.append(
        f"Standing body cells must fit a {cw_}x{ch_}px canvas; corpse/dead "
        f"cells must fit a {dw_}x{dh_}px canvas, lying down (wider than tall).")
    lines.append("Equipment:" + run.get("equipment", "helmet+item"))
    if _has_equipment(run):
        lines.append(
            "Separation rule: body and corpse cells are bare-headed with empty "
            "hands. Draw the weapon only in its item cell and the helmet only "
            "in its helmet cell; the game composites them onto the body at a "
            "grip and a head anchor. Do NOT paint a weapon or helmet into any "
            "body pose.")
    if run.get("anchor_rule"):
        if _has_equipment(run):
            lines.append(
                "Compositing anchors (where the game later attaches the "
                "separate item/helmet to the body — pose the EMPTY hand to "
                "match, but do NOT draw the item or helmet here): "
                + run["anchor_rule"])
        else:
            lines.append("Pose contract: " + run["anchor_rule"])
    lines.append("")
    lines.append("Hard requirements:")
    for r in _requirements(run):
        lines.append(f"  - {r}")
    lines.append("")
    lines.append("Canvas: 1024x1024, all cells on one sheet. Background: "
                 + _bg_phrase(style_name) + ".")
    if note:
        lines.append("")
        lines.append("Correction from the previous attempt:")
        for item in str(note).splitlines():
            item = item.strip()
            if item:
                lines.append(f"  - {item}")
    return "\n".join(lines)


def cmd_requests(root, race, role, note=None):
    run = sp.load_run(root, race, role)
    run.setdefault("_sheet_arg", None)
    style_name = RACE_STYLE.get(race)
    if not style_name:
        raise SystemExit(f"no style origin mapped for race {race!r}")
    style_path = root / "refs" / "style origins" / f"{style_name}.jpg"
    if not style_path.is_file():
        raise SystemExit(f"style origin missing: {style_path}")
    out = root / "refs" / "incoming" / race / role
    out.mkdir(parents=True, exist_ok=True)
    example = pick_example(race, run, root)
    rows = _slot_list(run)
    note_file = out / "note.txt"
    if note:
        note_file.write_text(str(note).strip() + "\n")
    elif note_file.is_file():
        note_file.unlink()
    note_text = note_file.read_text().strip() if note_file.is_file() else None
    brief_file = out / "brief.md"
    brief_text = brief_file.read_text().strip() if brief_file.is_file() else None
    prompt = build_prompt(run, style_name, example.name if example else None,
                          rows, note=note_text, brief=brief_text)
    (out / "prompt.txt").write_text(prompt)

    # The reference rasters only depend on the style origin, the example sheet
    # and the run contract.  A retry changes only the correction note, so the
    # unchanged rasters are left untouched instead of re-encoded every attempt.
    meta_key = _text_sha256(json.dumps({
        "version": "v1", "style": _file_sha256(style_path),
        "example": _file_sha256(example) if example else None,
        "contract": json.dumps({
            "rows": rows, "canvas": run.get("canvas"),
            "race": race, "role": role}, sort_keys=True),
    }, sort_keys=True))
    meta_path = out / ".cache" / "bundle.json"
    meta = _cache_read(meta_path) or {}
    images_ok = (
        meta.get("key") == meta_key
        and (out / "style_reference.jpg").is_file()
        and (out / "layout.png").is_file()
        and (out / "reference.png").is_file()
        and (not example or (out / example.name).is_file())
    )
    if not images_ok:
        (out / "style_reference.jpg").write_bytes(style_path.read_bytes())
        if example:
            shutil.copy(example, out / example.name)
        build_layout_png(run, out / "layout.png")
        build_reference_png(root, race, style_path, example, run,
                            out / "reference.png")
        _cache_write(meta_path, {"key": meta_key})
    request = {
        "race": race,
        "role": role,
        "style_reference": str(style_path),
        "style_name": style_name,
        "example_sheet": str(example) if example else None,
        "target_size": [1024, 1024],
        "layout": {
            "rows": rows,
            "canvas": {
                "body": run["canvas"]["body"],
                "dead": run["canvas"]["dead"],
                "bottom_body": run["canvas"]["bottom_body"],
                "bottom_dead": run["canvas"]["bottom_dead"],
                "margin": run["canvas"].get("margin", sp.MARGIN),
            },
            "frames": run["frames"],
            "equipment": run.get("equipment", "helmet+item"),
            "combos": run.get("combos", []),
        },
        "requirements": _requirements(run),
        "brief": brief_text,
    }
    sp.write_json(out / "request.json", request)
    print(f"built request bundle in {out.relative_to(root)}")
    print(f"  prompt.txt       {len(prompt)} chars")
    print(f"  layout.png       {img_size(out / 'layout.png')}")
    print(f"  reference.png    style origin + example sheet for the model")
    if brief_text:
        print(f"  brief.md         folded into prompt.txt")
    if example:
        print(f"  example_sheet    {example.name}")
    print("\nPOST the reference.png / style_reference.jpg / prompt.txt to the")
    print("image model; write the returned sheet as response.png under")
    print(f"refs/incoming/{race}/{role}/")


def img_size(p):
    im = Image.open(p)
    return f"{im.width}x{im.height}"


# ---------------------------------------------------------------------------
# brief - the LLM-authored text description that joins the two image refs
# ---------------------------------------------------------------------------

def _brief_prompt(run, style_name):
    slots = _slot_descriptions(run)
    cw_, ch_ = run["canvas"]["body"]
    dw_, dh_ = run["canvas"]["dead"]
    slot_lines = "\n".join(f"- {sid} <{cls}>" for sid, cls in slots)
    text = (
        "You are an art director writing the art description of one enemy "
        "sprite sheet.  Your text is handed to a text-to-image model as the "
        "third input, after two images: the race's style origin and an example "
        "sheet showing the grid format.  The two images already carry the "
        "palette, rendering style and camera; the example sheet already carries "
        "the grid.  Do not describe, cite or re-request either image.\n\n"
        f"Write the description for a {run['race']} {run['role']} enemy sprite "
        "sheet.\n\n"
        "Style of writing:\n"
        "- Plain descriptive prose about the character and its parts.  Never "
        "give instructions to the artist ('create', 'use the image', 'follow', "
        "'restate constraints') and never restate the task or the grid.\n"
        "- Do not name the reference images or refer to 'the style origin', "
        "'the example sheet' or 'the 3-column grid'.\n"
        "- Concrete nouns and adjectives only: silhouette, proportions, "
        "materials, colours, markings, pose.  No adjectives about technique "
        "(no 'high quality', 'detailed', 'masterpiece').\n\n"
        "Content, in this order:\n"
        f"1. One paragraph: the race's silhouette, proportions, palette "
        "(name the colours), materials and mood, grounded in what the style "
        "origin shows.\n"
        f"2. One sentence: how the figure reads from the side at {cw_}x{ch_}px "
        f"standing and {dw_}x{dh_}px as a corpse (wider than tall).\n"
        "3. One bullet per part below, in the given order, each describing "
        "that part's pose, silhouette and what is or is not drawn on it.\n\n"
        f"Parts (id <class>), in order:\n{slot_lines}\n\n"
    )
    if _has_equipment(run):
        text += (
            "Body and corpse parts are bare-headed with empty hands: describe "
            "the pose of the empty hand, but never put a weapon or a helmet on "
            "a body or corpse part. The weapon belongs only to the <item> "
            "parts and the helmet only to the <helmet> parts.\n")
    text += (
        "\nBackground and rendering rules to weave into the description in "
        "your own words (do not copy them as a list):\n"
        f"- background: {_bg_phrase(style_name)};\n"
        "- one isolated figure per cell, no touching neighbours;\n"
        "- hard 1px outline, posterised flat tones, about five colours;\n"
        "- no cast shadows, no anti-aliasing, no text.\n\n"
        "Answer with the paragraph, the sentence and the per-part bullets. "
        "No preamble, no JSON, no code fences."
    )
    return text


def _brief_fallback(run, style_name):
    """Deterministic brief built from the run contract + measured profile."""
    prof = STYLE_PROFILE.get(style_name, STYLE_PROFILE["rebel"])
    lines = [
        f"{run['race'].title()} {run['role']} sprite sheet, side view.",
        f"Style: match the {style_name} style origin — muted palette "
        f"(mean luminance ~{prof['ml']:.0f}, saturation ~{prof['ms']:.2f}, "
        f"~{prof['dark']:.0f}% near-black), hard 1px outline, posterised "
        "flat tones, about five dominant colours.",
        "Parts:",
    ]
    for sid, cls in _slot_descriptions(run):
        lines.append(f"- {sid} <{cls}>")
    lines.append(f"Constraints: {_bg_phrase(style_name)}; one isolated figure "
                 "per cell; no anti-aliasing; no text.")
    if _has_equipment(run):
        lines.append("Body and corpse parts are bare-headed with empty hands: "
                     "no weapon and no helmet on the body; weapons and helmets "
                     "appear only in their own cells.")
    return "\n".join(lines)


def _llm_brief(root, run, style_name, style_path, example):
    cfg = _llm_cfg(root)
    if not cfg["api_key"]:
        return None, "fallback"
    parts = [{"type": "text", "text": _brief_prompt(run, style_name)}]
    for label, path in (("style origin", style_path),
                        ("example sheet", example)):
        if path and Path(path).is_file():
            parts.append({"type": "text", "text": f"image: {label}"})
            parts.append({"type": "image_url", "image_url": {
                "url": _payload_img(path, cfg)}})
    ceiling = int(cfg["token_ceiling"])
    budget = min(4096, ceiling)
    # A brief must describe every part, so a mid-sentence cut is a defect.  Retry
    # with a doubled budget when the model reports finish_reason="length".
    while True:
        payload = _reasoning_fields(cfg, {
            "temperature": 0.2,
            "max_tokens": budget,
            "messages": [{"role": "user", "content": parts}],
        }, _payload_model(cfg))
        try:
            resp = _post_chat(cfg, payload)
        except SystemExit:
            return None, "fallback"
        except Exception:
            return None, "fallback"
        choice = (resp.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        text = (msg.get("content") or "").strip()
        if text and choice.get("finish_reason") == "length" and budget < ceiling:
            budget = min(budget * 2, ceiling)
            continue
        break
    if not text:
        return None, "fallback"
    if choice.get("finish_reason") == "length":
        print("  warning: brief hit the token ceiling and may be truncated")
    return text, cfg["model"]


def _brief_cache_key(run, style_name, style_path, example, use_llm, cfg):
    return _text_sha256(json.dumps({
        "version": BRIEF_CACHE_VERSION, "use_llm": bool(use_llm),
        "style_name": style_name, "race": run.get("race"),
        "role": run.get("role"),
        "style_sha": _file_sha256(style_path)
        if style_path and Path(style_path).is_file() else None,
        "example_sha": _file_sha256(example)
        if example and Path(example).is_file() else None,
        "contract": json.dumps({
            "rows": _slot_list(run), "canvas": run.get("canvas"),
            "frames": run.get("frames"), "equipment": run.get("equipment"),
            "anchor_rule": run.get("anchor_rule"),
        }, sort_keys=True),
        "model": _payload_model(cfg),
    }, sort_keys=True))


def cmd_brief(root, race, role, use_llm=True, force=False):
    """Write the LLM-authored text description for the sheet (a reference).

    The brief joins the style origin and the example sheet as the third input
    to the image model.  With no key, or on any LLM error, it falls back to a
    deterministic brief derived from the run contract so the flow never blocks
    on the text stage.
    """
    run, src = _load_run(root, race, role, None)
    style_name = RACE_STYLE.get(race)
    if not style_name:
        raise SystemExit(f"no style origin mapped for race {race!r}")
    out = root / "refs" / "incoming" / race / role
    out.mkdir(parents=True, exist_ok=True)
    style_path = root / "refs" / "style origins" / f"{style_name}.jpg"
    example = pick_example(race, run, root)
    cfg = _llm_cfg(root)
    cache_path = out / ".cache" / "brief.json"
    key = _brief_cache_key(run, style_name, style_path, example, use_llm, cfg)
    cached = _cache_read(cache_path)
    if (not force and cached and cached.get("key") == key
            and (out / "brief.md").is_file()):
        print(f"reusing brief in {out.relative_to(root)}/  "
              f"(model={cached.get('model')})")
        print(f"  brief.md   {cached.get('chars', 0)} chars")
        return 0

    text, model = (None, "fallback")
    if use_llm:
        # The brief is authored from the style origin + example sheet, so it
        # needs a model that can see them; stop hard if it cannot.
        _require_vision(root, cfg)
        text, model = _llm_brief(root, run, style_name, style_path, example)
    if not text:
        text, model = _brief_fallback(run, style_name), "fallback"

    sp.write_json(out / "brief.json", {
        "race": race, "role": role, "style": style_name,
        "model": model, "source": src, "text": text,
    })
    (out / "brief.md").write_text(text + "\n")
    _cache_write(cache_path, {"key": key, "model": model, "chars": len(text)})
    print(f"wrote brief in {out.relative_to(root)}/  (model={model})")
    print(f"  brief.md   {len(text)} chars")
    if model == "fallback":
        print("  (deterministic fallback — set LLM_API_KEY for the LLM brief)")
    return 0


# ---------------------------------------------------------------------------
# review
# ---------------------------------------------------------------------------

def _vision_tokens(vis):
    """Pull the token counts out of a vision reply's ``usage`` block."""
    usage = (vis or {}).get("usage") or {}
    details = usage.get("completion_tokens_details") or {}
    return {
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": details.get("reasoning_tokens"),
        "total_tokens": usage.get("total_tokens"),
    }


def _guide_frame_rows(sheet):
    """Rows of a sheet that are unbroken horizontal rules.

    A sheet that copies the layout guide's cell borders has rows spanning
    almost the full width in the non-background mask.  Real figure art leaves
    such rows empty (figures are isolated objects), so 3+ consecutive-ish
    full-width rules are a decisive "guide frames copied" signal.
    """
    try:
        im = np.asarray(Image.open(sheet).convert("RGB"), dtype=np.int32)
    except Exception:
        return []
    if im.ndim != 3 or im.shape[0] < 8 or im.shape[1] < 8:
        return []
    h, w, _ = im.shape
    bg = np.median(im.reshape(-1, 3)[::97], axis=0)
    rows = (np.abs(im - bg).sum(axis=2) > 60).sum(axis=1)
    return [int(y) for y in range(h) if rows[y] > 0.75 * w]


def cmd_review(root, race, role, sheet_arg=None, vision=True,
               vision_on_fail=False):
    # Review is only meaningful with a model that can see the pixels; stop
    # before doing any work if vision is requested but unavailable.
    vis_cfg = _require_vision(root) if vision else None
    if sheet_arg:
        sheet = Path(sheet_arg).expanduser().resolve()
        if not sheet.is_file():
            raise SystemExit(f"candidate sheet not found: {sheet}")
    else:
        sheet = _newest_response(root, race, role)
        if sheet is None:
            raise SystemExit(
                f"no sheet given and no response image under "
                f"refs/incoming/{race}/{role}/ to review")
    t_start = time.time()
    run, src = _load_run(root, race, role, sheet.name)
    style_name = RACE_STYLE[race]
    style_path = root / "refs" / "style origins" / f"{style_name}.jpg"
    prof = STYLE_PROFILE.get(style_name, STYLE_PROFILE["rebel"])
    t_profile = time.time()
    ref_fp = (fingerprint_cached(root, style_path)
              if style_path.is_file() else None)
    cand_fp = fingerprint_cached(root, sheet)

    t0 = time.time()
    rep, bound, rough_src, structural_cached = structural_bound(
        root, race, role, run, sheet)
    timing = {"profile": round(t0 - t_profile, 2),
              "structural": round(time.time() - t0, 2),
              "structural_cached": structural_cached}
    tokens = {}
    llm_calls = 0
    frame_rows = _guide_frame_rows(sheet)
    if len(frame_rows) >= 3:
        sp.note(rep, "segment", role, "guide frames copied",
                f"{len(frame_rows)} full-width rules at y={frame_rows[:6]}",
                "FAIL",
                "the model painted the layout guide's cell borders/labels "
                "into the sheet; the border rows merge every figure into one "
                "object, so nothing can be segmented. Ask for figure art only "
                "on a seamless background, with no cell borders, frames, grid "
                "lines, dividers or text.")
    c = sp.counts(rep)
    style = style_score(cand_fp, ref_fp, prof) if ref_fp else 0.0
    sp.note(rep, "style", role, "composite style score",
            f"{style:.2f}", "PASS" if style >= TOL["style_min"] else "WARN",
            "vs " + style_name)

    structural_ok = c["FAIL"] == 0
    verdict = "FAIL" if not structural_ok or (
        style < TOL["style_min"] and c["TODO"]) else (
            "WARN" if c["TODO"] or style < TOL["style_min"] else "PASS")

    # The blind text-to-image model cannot judge its own pixels; a vision LLM
    # gets the real rasters (candidate + style origin + layout), not an ASCII
    # dump, and its read is folded in as an advisory downgrade.  A structural
    # FAIL already decides the verdict (vision can only downgrade, never
    # rescue), so the expensive visual read is skipped unless explicitly asked
    # for a diagnosis with --vision-on-fail.
    vis = {"status": "skipped", "reason": "vision disabled"}
    vision_skipped_for_fail = False
    if vision and ref_fp is not None and not structural_ok \
            and not vision_on_fail:
        vis = {"status": "skipped",
               "reason": "structural FAIL is decisive; pass --vision-on-fail "
                         "for a visual explanation"}
        vision_skipped_for_fail = True
        sp.note(rep, "vision", role, "visual verdict", "skipped", "PASS",
                "structural FAIL already decides; vision would only downgrade")
    elif vision and ref_fp is not None:
        bundle = root / "refs" / "incoming" / race / role
        layout = bundle / "layout.png"
        brief_file = bundle / "brief.md"
        brief_text = brief_file.read_text().strip() \
            if brief_file.is_file() else None
        t_vision = time.time()
        vis, cfg = vision_review(root, run, sheet, style_path,
                                 layout if layout.is_file() else None,
                                 brief=brief_text, cfg=vis_cfg)
        timing["vision"] = round(time.time() - t_vision, 2)
        llm_calls = 0 if vis.get("cached") else 1
        tokens = _vision_tokens(vis)
        if vis["status"] == "ok":
            sp.note(rep, "vision", role, "visual verdict", vis["verdict"],
                    "PASS" if vis["verdict"] == "PASS" else "WARN",
                    f"style_match={vis.get('style_match')} "
                    f"grid={vis.get('is_grid')} model={vis.get('model')}")
            for p in vis.get("problems", []):
                sp.note(rep, "vision", role, "visual problem", p, "WARN")
            # The per-slot presence map is the contract gate: a part the run
            # requires and the pixel binder also could not find makes the
            # sheet unusable even if the palette and grid score well.  A slot
            # the binder DID segment is present regardless of a vision false
            # negative, so that read only downgrades to WARN.
            missing, soft_missing, unexpected, absent_ok = _presence_gate(
                run, vis, bound=bound)
            for sid in missing:
                sp.note(rep, "vision", sid, "slot present", "reported missing",
                        "FAIL", "the sheet is missing a required part")
            for sid in soft_missing:
                sp.note(rep, "vision", sid, "slot present",
                        "model said missing, binder found it", "WARN",
                        "the pixels are there; the vision read is a false "
                        "negative, not a rejection")
            if unexpected:
                sp.note(rep, "vision", role, "unknown slots",
                        ", ".join(unexpected), "WARN",
                        "the model reported slots not in the contract")
            vis["presence"] = {"missing": missing,
                               "soft_missing": soft_missing,
                               "unexpected": unexpected,
                               "absent_by_design": absent_ok}
        else:
            sp.note(rep, "vision", role, "visual verdict",
                    vis["status"], "TODO", vis.get("reason", ""))
    c = sp.counts(rep)
    # A missing-slot FAIL from the presence gate must hard-stop the sheet even
    # though vision is otherwise advisory.
    verdict = "FAIL" if c["FAIL"] else _combine_verdict(verdict, vis)

    out = root / "refs" / "incoming" / race / role / "review"
    out.mkdir(parents=True, exist_ok=True)
    sp.write_report(out / "report.csv", rep)
    if rough_src and Path(rough_src).is_file():
        shutil.copy(rough_src, out / "roughness.png")
    suggestions = _suggestions(rep, cand_fp, prof)
    suggestions += [f"vision: {p}" for p in vis.get("problems", [])]
    suggestions += [f"vision fix: {p}" for p in vis.get("fix", [])]
    timing["total"] = round(time.time() - t_start, 2)
    results = {
        "sheet": sheet.name,
        "verdict": verdict,
        "counts": c,
        "style_score": round(style, 3),
        "run_source": src,
        "candidate": cand_fp,
        "reference": ref_fp,
        "vision": vis,
        "suggestions": suggestions,
        "timing": timing,
        "tokens": tokens,
        "llm_calls": llm_calls,
    }
    sp.write_json(out / "results.json", results)
    sp.write_json(out / "vision.json", vis)
    sp.print_summary(rep, f"REVIEW {race}/{role} {sheet.name}")
    print(f"\nstyle score    : {style:.2f} (threshold {TOL['style_min']})")
    print(f"layout source  : {src}")
    if vis["status"] == "ok":
        print(f"vision review  : {vis['verdict']} "
              f"(style_match {vis.get('style_match')}, grid "
              f"{vis.get('is_grid')}, {vis.get('model')}, "
              f"{vis.get('elapsed_s')}s)")
        for p in vis.get("problems", []):
            print(f"  - {p}")
        for f in vis.get("fix", []):
            print(f"  fix: {f}")
        pres = vis.get("presence") or {}
        if pres.get("missing"):
            print(f"  missing parts: {', '.join(pres['missing'])}")
        if pres.get("soft_missing"):
            print(f"  false-negative parts (pixels present): "
                  f"{', '.join(pres['soft_missing'])}")
    else:
        print(f"vision review  : {vis['status']} ({vis.get('reason', '')})")
    print(f"verdict        : {verdict}")
    print(f"review written : {out.relative_to(root)}/ ")
    return 0


def cmd_inspect(root, race, role, sheet_arg=None):
    """Pre-asset gate: per-slot presence + style match, no asset work.

    This is the human-facing read of the same vision pass ``review`` folds
    into its verdict.  It answers two questions about a freshly generated
    sheet: does it match the style origin, and does every part the run
    contract requires actually appear.  A missing required slot fails the
    gate outright.
    """
    vis_cfg = _require_vision(root)
    if sheet_arg:
        sheet = Path(sheet_arg).expanduser().resolve()
        if not sheet.is_file():
            raise SystemExit(f"candidate sheet not found: {sheet}")
    else:
        sheet = _newest_response(root, race, role)
        if sheet is None:
            raise SystemExit(f"no sheet given and no response image under "
                             f"refs/incoming/{race}/{role}/ to inspect")
    run, src = _load_run(root, race, role, sheet.name)
    style_name = RACE_STYLE[race]
    style_path = root / "refs" / "style origins" / f"{style_name}.jpg"
    prof = STYLE_PROFILE.get(style_name, STYLE_PROFILE["rebel"])
    ref_fp = (fingerprint_cached(root, style_path)
              if style_path.is_file() else None)
    cand_fp = fingerprint_cached(root, sheet)
    style = style_score(cand_fp, ref_fp, prof) if ref_fp else 0.0

    bundle = root / "refs" / "incoming" / race / role
    layout = bundle / "layout.png"
    brief_file = bundle / "brief.md"
    brief_text = brief_file.read_text().strip() if brief_file.is_file() else None
    t_inspect = time.time()
    t_stage = time.time()
    vis, _cfg = vision_review(root, run, sheet, style_path,
                              layout if layout.is_file() else None,
                              brief=brief_text, cfg=vis_cfg)
    timing = {"vision": round(time.time() - t_stage, 2),
              "vision_cached": bool(vis.get("cached"))}
    # Presence is a pixel fact: the structural binder decides what actually
    # exists, so a vision false negative on a bound slot is not a rejection.
    t_stage = time.time()
    rep, bound, _rough, structural_cached = structural_bound(
        root, race, role, run, sheet)
    struct_fail = any(r["verdict"] == "FAIL" for r in rep)
    timing["structural"] = round(time.time() - t_stage, 2)
    timing["structural_cached"] = structural_cached
    timing["total"] = round(time.time() - t_inspect, 2)

    out = bundle / "inspect"
    out.mkdir(parents=True, exist_ok=True)
    record = {"sheet": sheet.name, "style_score": round(style, 3),
              "run_source": src, "vision": vis, "timing": timing,
              "tokens": _vision_tokens(vis),
              "llm_calls": 0 if vis.get("cached") else 1,
              "structural_cached": structural_cached,
              "structural_fail": struct_fail}

    print(f"INSPECT {race}/{role}  {sheet.name}")
    print(f"  style score : {style:.2f} (threshold {TOL['style_min']})")
    if vis["status"] == "timeout":
        # Bounded latency instead of a blocked run: the structural binder has
        # already confirmed every required frame binds a body part, so the gate
        # degrades to style + structural and says so loudly.
        print(f"  vision      : TIMEOUT after {vis.get('elapsed_s')}s "
              f"({vis.get('reason', '')})")
        print("  presence    : structural binder only (no visual per-slot map)")
        gate = "FAIL" if struct_fail else "PASS"
        if gate == "PASS" and style < TOL["style_min"]:
            gate = "WARN"
        sp.write_json(out / "inspect.json", dict(record, gate=gate))
        print(f"  gate        : {gate} (degraded: no vision verdict)")
        return 1 if gate == "FAIL" else 0
    if vis["status"] != "ok":
        raise SystemExit(
            "STOPPED: the inspect gate needs a vision-capable LLM, but the "
            "vision pass did not produce a verdict.\n"
            f"  reason: {vis.get('reason', vis['status'])}\n"
            "  The gate cannot confirm style match or part presence without "
            "seeing the pixels; fix the vision LLM and rerun.")

    print(f"  vision      : {vis['verdict']} "
          f"(style_match {vis.get('style_match')}, grid {vis.get('is_grid')})")
    missing, soft_missing, _unexpected, absent_ok = _presence_gate(
        run, vis, bound=bound)
    print("  parts:")
    for sid, _cls in _slot_descriptions(run):
        if sid in absent_ok:
            state = "absent-by-design"
        elif sid in missing:
            state = "MISSING"
        elif sid in soft_missing:
            state = "ok (model said missing; pixels present)"
        else:
            state = "ok"
        print(f"    {sid:<16} {state}")
    for p in vis.get("problems", []):
        print(f"  problem: {p}")
    for f in vis.get("fix", []):
        print(f"  fix: {f}")

    gate = "FAIL" if (missing or struct_fail) else "PASS"
    if gate == "PASS" and (vis["verdict"] != "PASS"
                           or style < TOL["style_min"]):
        gate = "WARN"
    print(f"  gate        : {gate}")
    if gate == "WARN":
        print("  note        : usable but flawed; review the notes above. "
              "Nothing required is missing, so the sheet may be handed off.")
    sp.write_json(out / "inspect.json", dict(record, gate=gate))
    return 1 if gate == "FAIL" else 0


def _suggestions(rep, cand_fp, prof):
    sug = []
    for r in rep:
        if r["verdict"] == "FAIL":
            sug.append(f"{r['stage']}/{r['check']}: {r['note'] or r['value']}")
    if cand_fp["colours_16"] > 260:
        sug.append("too many colours — ask for posterised flat tones")
    if cand_fp["mean_sat"] > prof["ms"] + TOL["sat"]:
        sug.append("too saturated — mute toward the style origin")
    if cand_fp["dark_share"] < prof["dark"] - TOL["dark"]:
        sug.append("scene too light — darken the ground/figure band")
    return sug


# ---------------------------------------------------------------------------
# handoff
# ---------------------------------------------------------------------------

def cmd_handoff(root, race, role, sheet_arg):
    sheet = Path(sheet_arg).expanduser().resolve()
    if not sheet.is_file():
        raise SystemExit(f"sheet not found: {sheet}")
    run, src = _load_run(root, race, role, sheet.name)
    # The classic pipeline resolves sheets flat under refs/<race>/ only
    # (see sprite_pipeline.resolve_sheet); run.yaml sits in the nested
    # refs/<race>/<role>/ dir.  Use the run's exact sheet name so it lands
    # where analyze/finalize will look, and never double the extension.
    target_name = run.get("sheet") or f"{role}_sheet"
    if "." not in Path(target_name).name:
        target_name = f"{target_name}{sheet.suffix}"
    target = root / "refs" / race / target_name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(sheet, target)

    # A brand-new race/role has no run.yaml yet; emit one from the bundle
    # layout so the classic pipeline can consume the sheet immediately.
    if not sp.run_path(root, race, role).is_file():
        _emit_run_yaml(root, race, role, run)
        source_note = f"  run.yaml emitted from {src}"
    else:
        source_note = f"  run.yaml already present"

    print(f"copied {sheet.name} -> {target.relative_to(root)}")
    if source_note:
        print(source_note)
    print("\nnext steps:")
    print(f"  python3 sprite_pipeline.py analyze {target.name} {race} {role}")
    print(f"  python3 sprite_pipeline.py finalize {race} {role}")
    print("  python3 verify_assets.py")
    return 0


def _emit_run_yaml(root, race, role, run):
    """Write refs/<race>/<role>/run.yaml from the request-bundle layout."""
    path = sp.run_path(root, race, role)
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas = run["canvas"]
    body = {
        "race": race,
        "role": role,
        "sheet": run.get("sheet") or f"{role}_sheet.jpg",
        "hand_edited": bool(run.get("hand_edited")),
        "canvas": {
            "body": list(canvas["body"]),
            "bottom_body": int(canvas.get("bottom_body",
                                          canvas["body"][1])),
            "dead": list(canvas["dead"]),
            "bottom_dead": int(canvas.get("bottom_dead", 0) or
                               canvas["dead"][1]),
            "margin": int(canvas.get("margin", sp.MARGIN)),
        },
        "rows": _rows_to_yaml(run["rows"]),
        "frames": list(run.get("frames", [])),
        "combos": list(run.get("combos", [])),
        "equipment": run.get("equipment", "helmet+item"),
        "frame_ms": run.get("frame_ms", 120),
        "runner_frame_ms": run.get("runner_frame_ms", 90),
        "gif_scale": run.get("gif_scale", 4),
        "corpse_item": run.get("corpse_item", True),
        "accent_hues": list(run.get("accent_hues", [330, 15])),
    }
    path.write_text(yaml.safe_dump(body, sort_keys=False, allow_unicode=True))
    print(f"wrote run.yaml with the contract layout: {path}")


def _rows_to_yaml(rows):
    """Normalise bundle rows (id/class slots) to the run.yaml row format."""
    out = []
    for band in rows:
        slots = []
        for s in band["slots"]:
            if isinstance(s, dict):
                slots.append({"id": s["id"], "class": s.get("class", "body")})
            else:
                slots.append({"id": s, "class": "body"})
        row = {"y": [float(band["y"][0]), float(band["y"][1])], "slots": slots}
        # A stacked equipment band loses its binding rule here otherwise, and
        # the classic pipeline then binds the objects as one flat row.
        if band.get("group_by"):
            row["group_by"] = band["group_by"]
        if band.get("split"):
            row["split"] = list(band["split"])
        out.append(row)
    return out


# ---------------------------------------------------------------------------
# generate - POST the request bundle to the image model
# ---------------------------------------------------------------------------

def _provider_cfg(root):
    """Read [provider] from a provider.toml / provider.json in the root."""
    toml = root / "provider.toml"
    if toml.is_file():
        text = toml.read_text()
        cfg = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            cfg[k.strip()] = v.strip().strip('"').strip("'")
        return cfg
    js = root / "provider.json"
    if js.is_file():
        return json.loads(js.read_text())
    return {}


# Gateway defaults (PlusVibeAPI).  Overridable by provider.toml / env.
GATEWAY_DEFAULTS = {
    "base_url": "https://plusvibeapi.ru",
    "model": "nano-banana-2.1",
    "timeout": 180,
    "poll_interval": 4.0,
    "poll_timeout": 360.0,
    # The asset pipeline consumes 1024x1024 part canvases, so a 1K render loses
    # nothing downstream.  2K stays available from provider.toml for an A/B.
    "resolution": "1K",
    # reference.png is a composite of the style origin and the example sheet,
    # both of which are uploaded on their own; it is not sent unless asked.
    "include_composite": False,
    "upload_workers": 3,
}


def _gateway_cfg(root):
    """Merge provider.toml/json + env into the gateway client settings.

    The API key is read from ``api_key`` in the provider file or from
    ``NanoBanana_API_KEY`` / ``IMAGE_MODEL_API_KEY``.  The base URL and model
    come from the provider file, else ``IMAGE_MODEL_URL`` / ``IMAGE_MODEL``,
    else the gateway defaults.  ``dry_run`` (quote-only) can be forced here or
    by ``SPRITE_DRY_RUN=1``.
    """
    p = _provider_cfg(root)
    cfg = dict(GATEWAY_DEFAULTS)
    # Env overrides the provider file, so a run can be redirected at a local
    # fake server (IMAGE_MODEL_URL=... IMAGE_MODEL_API_KEY=fake) without
    # editing provider.toml.  The file supplies the defaults.
    cfg["base_url"] = (os.environ.get("IMAGE_MODEL_URL")
                       or p.get("base_url") or cfg["base_url"])
    cfg["model"] = (os.environ.get("IMAGE_MODEL")
                    or p.get("model") or cfg["model"])
    cfg["api_key"] = (os.environ.get("IMAGE_MODEL_API_KEY")
                      or p.get("api_key")
                      or os.environ.get("NanoBanana_API_KEY") or "")
    if p.get("timeout"):
        cfg["timeout"] = int(p["timeout"])
    if p.get("poll_interval"):
        cfg["poll_interval"] = float(p["poll_interval"])
    if p.get("poll_timeout"):
        cfg["poll_timeout"] = float(p["poll_timeout"])
    cfg["resolution"] = (os.environ.get("IMAGE_MODEL_RESOLUTION")
                         or p.get("resolution") or cfg["resolution"])
    if p.get("include_composite") is not None:
        cfg["include_composite"] = str(p["include_composite"]).lower() in (
            "1", "true", "yes")
    if p.get("upload_workers"):
        cfg["upload_workers"] = max(1, int(p["upload_workers"]))
    env_dry = os.environ.get("SPRITE_DRY_RUN", "").lower()
    cfg["dry_run"] = str(p.get("dry_run", "")).lower() in ("1", "true", "yes") \
        or env_dry in ("1", "true", "yes")
    # Live submissions (which spend credits) require an explicit opt-in, so a
    # key merely present in the environment can never trigger a charge.
    env_live = os.environ.get("SPRITE_ALLOW_LIVE", "").lower()
    cfg["allow_live"] = str(p.get("allow_live", "")).lower() in ("1", "true", "yes") \
        or env_live in ("1", "true", "yes")
    return cfg


def _attempt_state(out):
    """Load or initialise the per-sheet attempt counter."""
    p = out / "attempt.json"
    if p.is_file():
        try:
            st = json.loads(p.read_text())
            st.setdefault("attempt", 0)
            st.setdefault("cap", 3)
            st.setdefault("history", [])
            return st
        except Exception:
            pass
    return {"attempt": 0, "cap": 3, "history": []}


def _attempt_note(vis, suggestions):
    """Turn a failed review into a short correction paragraph for the model."""
    lines = []
    if vis.get("status") == "ok":
        lines.extend(vis.get("problems", []))
        lines.extend(f"fix: {f}" for f in vis.get("fix", []))
    else:
        lines.extend(suggestions)
    seen, out = set(), []
    for item in lines:
        item = str(item).strip()
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return "\n".join(out)


def _sheet_opts(gw_cfg):
    """Model opts for a 1:1 pixel-art sheet (references are added later)."""
    return {
        "aspect_ratio": "1:1",
        "resolution": gw_cfg.get("resolution", "1K"),
        "output_format": "png",
    }


CAPS_TTL = 86400  # gateway capability sheet: re-probe once a day


def _gateway_caps(gw, gw_cfg, root):
    """Read ``/v1/model-capabilities`` once per (gateway, model), free.

    The probe is recorded before any optional field (batch size, multi-output)
    is considered, so the flow only builds on what the gateway advertises.  A
    missing endpoint is cached as unknown, not as a failure: the flow then
    simply never uses an optional field.
    """
    cache = root / ".cache" / "gateway_caps.json"
    key = f"{gw_cfg['base_url']}|{gw_cfg['model']}"
    blob = _cache_read(cache) or {}
    hit = (blob.get("entries") or {}).get(key)
    if hit and time.time() - float(hit.get("at") or 0) < CAPS_TTL:
        return hit["caps"]
    caps = gw.capabilities()
    blob.setdefault("entries", {})[key] = {"at": time.time(), "caps": caps}
    _cache_write(cache, blob)
    return caps


def _report_caps(caps, gw_cfg):
    """Print the capability verdict in one line (never raises)."""
    if not caps.get("supported"):
        print("  capabilities: unknown "
              f"({str(caps.get('reason'))[:60]}) — optional fields disabled")
        return
    opts = caps.get("opts") or {}
    names = sorted(opts) if isinstance(opts, dict) else list(opts)
    print(f"  capabilities: {len(names)} option(s) advertised"
          + (f": {', '.join(names[:8])}" if names else ""))


def _post_sheet(out, gw_cfg, target, root, dry_run=False):
    """Generate one sheet through the gateway and write it to ``target``.

    Uploads the style origin, example sheet and grid layout (plus the
    ``reference.png`` composite only when ``include_composite`` is set), quotes
    the job (free), then either stops (``dry_run``) or submits, polls and
    downloads the raster.  The gateway returns a URL that expires in ~5 days,
    so the bytes are pulled immediately into the bundle.
    """
    from nb_gateway import Gateway, GatewayError

    prompt = (out / "prompt.txt").read_text()
    refs = []
    wanted = ["style_reference.jpg", "layout.png"]
    if gw_cfg.get("include_composite"):
        wanted.insert(1, "reference.png")
    for name in wanted:
        p = out / name
        if p.is_file():
            refs.append(p)
    # The example sheet keeps its original name in the bundle.
    for p in out.iterdir():
        if p.suffix.lower() in (".jpg", ".jpeg", ".png") \
                and "sheet" in p.stem.lower() and p not in refs:
            refs.append(p)

    gw = Gateway(
        api_key=gw_cfg["api_key"],
        base_url=gw_cfg["base_url"],
        model=gw_cfg["model"],
        timeout=gw_cfg.get("timeout", 180),
        poll_interval=gw_cfg.get("poll_interval", 4.0),
        poll_timeout=gw_cfg.get("poll_timeout", 360.0),
        file_cache=out / ".cache" / "gateway_files.json",
        upload_workers=gw_cfg.get("upload_workers", 3),
    )
    print(f"POST {gw_cfg['base_url']}/api/media/generate  model={gw_cfg['model']}")
    caps = _gateway_caps(gw, gw_cfg, root)
    _report_caps(caps, gw_cfg)
    try:
        res = gw.generate(prompt, refs=refs, opts=_sheet_opts(gw_cfg),
                          dry_run=dry_run, dest=target)
    except GatewayError as exc:
        raise SystemExit(f"gateway error: {exc}")
    res["capabilities"] = caps.get("opts") if caps.get("supported") else None

    if res.get("dry_run"):
        q = res["quote"]
        print("\nDRY RUN — no job submitted, nothing charged.")
        print(f"  quote price : {q.get('priceRub')} RUB")
        print(f"  charge basis: {q.get('chargeBasis')}")
        print(f"  refs        : {len(res['uploaded'])} uploaded "
              f"{res['uploaded']}")
        print(f"  opts        : {res['opts']}")
        print("Rerun without --dry-run (and with the key) to generate.")
        return None

    im = Image.open(target)
    print(f"saved {target.relative_to(root)}  {im.width}x{im.height}  "
          f"cost={res.get('cost_rub')} RUB")
    return res


def cmd_generate(root, race, role, review=True, vision=True, reset=False,
                 cap=None, dry_run=None, vision_on_fail=False):
    """Generate the sheet through the nano-banana gateway and review it.

    Reads gateway settings from provider.toml / provider.json / env, uploads
    the reference bundle to the Files API, quotes the job (free), then either
    stops (``dry_run``) or submits, polls ``/api/media/jobs`` and downloads the
    raster as ``response.png``.  With ``review`` it runs the layout-aware
    reviewer; on a non-PASS verdict the failure notes are fed back into a
    rebuilt prompt and the sheet is regenerated, capped at ``attempt.json``'s
    ``cap`` (3) before a human is asked.  Every attempt is quarantined under
    ``attempts/``.
    """
    out = root / "refs" / "incoming" / race / role
    bundle = out / "request.json"

    # Generating costs credits and is only useful if the resulting sheet can be
    # reviewed visually; stop before spending if the reviewer cannot see.
    # The gate runs before any disk or network work, so a blind reviewer is
    # reported even when the bundle has not been built yet.
    if review and vision:
        _require_vision(root)

    gw_cfg = _gateway_cfg(root)
    if dry_run is None:
        dry_run = gw_cfg["dry_run"]
    if not gw_cfg["api_key"]:
        if not dry_run:
            raise SystemExit(
                "no gateway api key configured.\n"
                "put api_key=... in provider.toml (project root) or export "
                "NanoBanana_API_KEY.\n"
                "To validate the request shape without a key, use --dry-run "
                "with a reachable endpoint, or point base_url at the fake "
                "provider (see IMAGE_MODEL_FLOW.md).")
    elif not dry_run and not gw_cfg["allow_live"]:
        raise SystemExit(
            "live generation is locked.\n"
            "A gateway api key is present, but submitting spends real credits, "
            "so it needs an explicit opt-in:\n"
            "  - export SPRITE_ALLOW_LIVE=1   (or add allow_live = true to "
            "provider.toml), or\n"
            "  - use --dry-run to upload + quote without charging.\n"
            "Until then the request bundle is the deliverable.")

    if reset:
        for p in (out / "attempt.json", out / "note.txt"):
            if p.is_file():
                p.unlink()
        # Rebuild the bundle so a stale correction note baked into prompt.txt
        # does not leak into the fresh round.
        cmd_requests(root, race, role)

    if not bundle.is_file():
        raise SystemExit(f"request bundle missing: {bundle}\n"
                         "run `ai_sprite_flow.py requests <race> <role>` first")

    state = _attempt_state(out)
    if cap is not None:
        state["cap"] = int(cap)
    cap = int(state.get("cap", 3))
    target = out / "response.png"
    attempts_dir = out / "attempts"
    attempts_dir.mkdir(parents=True, exist_ok=True)
    start = int(state.get("attempt", 0))
    # Phase 0: the time spent rebuilding the request bundle before an attempt
    # is part of that attempt's cost, so it lands in its history row.
    pending_requests = 0.0

    if start >= cap:
        raise SystemExit(
            f"attempt cap reached ({start}/{cap}) in {out.relative_to(root)}/\n"
            "inspect attempts/ + review/ and the correction note, then rerun "
            "with --reset to start a fresh round.")

    for n in range(start + 1, cap + 1):
        attempt_started = time.time()
        state["attempt"] = n
        sp.write_json(out / "attempt.json", state)
        print(f"\n== attempt {n}/{cap} ==")
        gw_res = _post_sheet(out, gw_cfg, target, root, dry_run=dry_run)
        if gw_res is None:
            return 0  # dry run: quote only, nothing to review
        gw_timing = dict(gw_res.get("timing") or {})
        gw_uploads = dict(gw_res.get("uploads") or {})

        attempt_copy = attempts_dir / f"attempt_{n:02d}.png"
        attempt_copy.write_bytes(target.read_bytes())

        def _timings(review_timing=None):
            t = {"requests": round(pending_requests, 2)}
            t.update(gw_timing)
            t.update(review_timing or {})
            t["total"] = round(sum(v for k, v in t.items()
                                   if k != "total" and k != "requests")
                               + pending_requests, 2)
            return t

        if not review:
            state["history"].append({"attempt": n, "verdict": "UNREVIEWED",
                                     "gateway": gw_timing,
                                     "uploads": gw_uploads,
                                     "timing": _timings()})
            sp.write_json(out / "attempt.json", state)
            return 0

        print()
        cmd_review(root, race, role, str(target), vision=vision,
                   vision_on_fail=vision_on_fail)
        res = json.loads((out / "review" / "results.json").read_text())
        verdict = res["verdict"]
        state["history"].append({
            "attempt": n, "verdict": verdict,
            "style_score": res.get("style_score"),
            "sheet": str(attempt_copy.relative_to(root)),
            "gateway": gw_timing,
            "uploads": gw_uploads,
            "review": {"timing": res.get("timing"),
                       "tokens": res.get("tokens"),
                       "llm_calls": res.get("llm_calls")},
            "timing": _timings(res.get("timing")),
            "wall_s": round(time.time() - attempt_started, 2),
        })
        pending_requests = 0.0
        sp.write_json(out / "attempt.json", state)
        print(f"attempt {n} verdict: {verdict}")

        if verdict == "PASS":
            print(f"accepted on attempt {n}/{cap}: {target.relative_to(root)}")
            return 0

        note = _attempt_note(res.get("vision", {}), res.get("suggestions", []))
        if n == cap:
            break
        if note:
            print(f"re-prompting with {len(note.splitlines())} correction(s)")
            t0 = time.time()
            cmd_requests(root, race, role, note=note)
            pending_requests = time.time() - t0

    print(f"\nattempt cap reached ({cap}); {attempts_dir.relative_to(root)}/ "
          "holds every try, response.png is the last one.")
    print("inspect the FAIL/WARN notes, adjust the request, or rerun with "
          "--reset.")
    return 1


# ---------------------------------------------------------------------------
# run - the end-to-end orchestrator
# ---------------------------------------------------------------------------

def cmd_run(root, race, role, vision=True, cap=None, dry_run=None):
    """Drive one race/role from brief to an analyzed sheet.

    Stages: brief -> requests -> generate -> inspect -> handoff -> analyze.
    It stops before ``finalize`` on purpose: phase A writes *proposal* anchors
    and parts, and finalize consumes human-approved copies.  Without a gateway
    key the run prepares the brief and request bundle and stops cleanly, so the
    flow can be exercised before the key is supplied; ``--dry-run`` uploads and
    quotes but never charges.
    """
    print("=" * 78)
    print(f"RUN  {race}/{role}")
    print("=" * 78)
    timing = {}
    t = time.time()

    # The whole run is image-in/image-out; if a visual verdict is requested but
    # the reviewer LLM cannot see, stop immediately before any work.
    if vision:
        _require_vision(root)

    # 1. LLM-authored text brief (falls back to a deterministic brief).  The
    #    LLM brief reads the style origin + example sheet, so it only runs when
    #    vision is enabled; --no-vision uses the deterministic brief.
    cmd_brief(root, race, role, use_llm=vision)
    # 2. Request bundle: prompt.txt + layout.png + reference.png.
    t = _stage(timing, "brief", t)
    cmd_requests(root, race, role)
    t = _stage(timing, "requests", t)

    # 3. Generation needs the gateway key *and* an explicit live opt-in.
    #    Until both are present the bundle is the deliverable; stop here
    #    rather than fail or spend credits.
    gw_cfg = _gateway_cfg(root)
    if dry_run is None:
        dry_run = gw_cfg["dry_run"]
    if not gw_cfg["api_key"] and not dry_run:
        print("\nNo gateway key configured (provider.toml api_key= or "
              "NanoBanana_API_KEY).")
        print("The brief + request bundle are ready in "
              f"refs/incoming/{race}/{role}/.")
        print("Once the nano-banana key is available, rerun `run` (or "
              "`generate`) to continue.")
        return _write_run_timing(root, race, role, timing)
    if gw_cfg["api_key"] and not dry_run and not gw_cfg["allow_live"]:
        print("\nLive generation is locked (a key is present, but submitting "
              "spends credits).")
        print("The brief + request bundle are ready in "
              f"refs/incoming/{race}/{role}/.")
        print("To spend credits, export SPRITE_ALLOW_LIVE=1 (or set "
              "allow_live = true in provider.toml) and rerun; use --dry-run to "
              "upload + quote for free.")
        return _write_run_timing(root, race, role, timing)

    # 4. Generate (upload + quote + submit + poll + review/re-prompt loop).
    rc = cmd_generate(root, race, role, review=True, vision=vision, cap=cap,
                      dry_run=dry_run)
    t = _stage(timing, "generate", t)
    if rc != 0:
        print("\nGeneration did not reach PASS; stopping before handoff.")
        return _write_run_timing(root, race, role, timing, code=1)
    if dry_run:
        print("\nDry run complete: request bundle + upload + quote validated.")
        print("Rerun without --dry-run (and with the key) to generate the "
              "sheet and continue to handoff.")
        return _write_run_timing(root, race, role, timing)

    # 5. Pre-asset gate: style match + every required part present.
    sheet = _newest_response(root, race, role)
    if sheet is None:
        print("No response sheet found after generation; stopping.")
        return _write_run_timing(root, race, role, timing, code=1)
    if vision:
        if cmd_inspect(root, race, role, str(sheet)) != 0:
            print("\nInspect gate did not PASS; stopping before handoff.")
            return _write_run_timing(root, race, role, timing, code=1)
    else:
        print("Skipping inspect gate (--no-vision): no visual part/style "
              "verdict; handing off on the programmatic review alone.")
    t = _stage(timing, "inspect", t)

    # 6. Hand off the accepted sheet and run phase A (analyze).
    cmd_handoff(root, race, role, str(sheet))
    run, _ = _load_run(root, race, role, sheet.name)
    target_name = run.get("sheet") or f"{role}_sheet"
    if "." not in Path(target_name).name:
        target_name = f"{target_name}{sheet.suffix}"
    sp.analyze(root, target_name, race, role)
    _stage(timing, "handoff_analyze", t)

    print("\n" + "=" * 78)
    print(f"RUN reached phase A for {race}/{role}.")
    print("Next: review phase_a/anchors_proposal.json + parts_proposal.json,")
    print("approve them (rename to anchors.json / parts.json), then:")
    print(f"  python3 sprite_pipeline.py finalize {race} {role}")
    print("  python3 verify_assets.py")
    return _write_run_timing(root, race, role, timing)


def _write_run_timing(root, race, role, timing, code=0):
    """Persist the run-level stage timings (Phase 0 baseline record)."""
    if not timing:
        return code
    out = root / "refs" / "incoming" / race / role
    timing = dict(timing)
    timing["total"] = round(sum(v for v in timing.values()), 2)
    sp.write_json(out / "run_timing.json", timing)
    print("\nrun timing: " + ", ".join(f"{k} {v}s"
                                       for k, v in timing.items()))
    return code


# ---------------------------------------------------------------------------
# selfcheck
# ---------------------------------------------------------------------------

def _make_broken_sheet(src, dest):
    """Blank the whole first body band so its frames genuinely vanish."""
    img = Image.open(src).convert("RGB")
    a = np.asarray(img).astype(np.float32)
    bg = np.median(a.reshape(-1, 3), axis=0)
    h = a.shape[0]
    a[: int(h * 0.37), :] = bg
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(dest)


def _role_of(p: Path):
    name = p.name.replace("_sheet", "").replace(".jpg", "").replace(".png", "")
    return name if name else "shooter"


def cmd_selfcheck(root, vision=False):
    fails = []
    gold = []
    for role in ("shooter", "runner", "shield", "melee", "heavy"):
        for ext in ("jpg", "png"):
            p = root / "refs" / "rebels" / f"{role}_sheet.{ext}"
            if p.is_file():
                gold.append(p)
                break
    if not gold:
        raise SystemExit("no gold sheets found under refs/rebels/")
    print("== gold sheets (must PASS or WARN, never FAIL) ==")
    for p in gold:
        role = _role_of(p)
        cmd_review(root, "rebels", role, str(p), vision=vision)
        res = json.loads((root / "refs" / "incoming" / "rebels" / role
                          / "review" / "results.json").read_text())
        if res["verdict"] == "FAIL":
            fails.append((p.name, res["verdict"]))
        print(f"  {p.name} -> {res['verdict']}")
    print("== broken sheet (must FAIL) ==")
    broken = root / "refs" / "incoming" / "broken_sheet.png"
    broken.parent.mkdir(parents=True, exist_ok=True)
    _make_broken_sheet(gold[0], broken)
    role = _role_of(gold[0])
    # The vision pass must not be able to rescue a structurally broken sheet,
    # so the broken case always runs the hard gate alone.
    cmd_review(root, "rebels", role, str(broken), vision=False)
    res = json.loads((root / "refs" / "incoming" / "rebels" / role
                      / "review" / "results.json").read_text())
    print(f"  broken_sheet.png -> {res['verdict']}")
    if res["verdict"] != "FAIL":
        fails.append(("broken_sheet.png", res["verdict"]))
    if fails:
        print(f"\nSELF-CHECK FAILED: {fails}")
        return 1
    print("\nSELF-CHECK PASSED")
    return 0


def cmd_batch(root, pairs, jobs=2, vision=True, cap=None, dry_run=None,
              stop_on_fail=False):
    """Run several independent (race, role) flows concurrently.

    Each pair owns ``refs/incoming/<race>/<role>/`` exclusively, so the only
    shared state is stdout and the gateway's rate limit; the work itself is
    independent.  Each pair is run as its own ``run`` process so a crash or a
    hard stop in one pair cannot take the others down, and its output is
    replayed as one block instead of interleaving mid-line.

    ``jobs`` is capped at 4: the gateway is the bottleneck and a wide pool
    multiplies spend without shortening wall-clock much.  ``--dry-run`` and
    ``--no-vision`` are forwarded unchanged; the poll/vision caches are per
    directory, so concurrent dry runs share nothing by accident.
    """
    if not pairs:
        raise SystemExit("batch needs at least one race/role pair")
    jobs = max(1, min(int(jobs), 4, len(pairs)))
    exe = str(Path(__file__).resolve())
    flags = []
    if not vision:
        flags.append("--no-vision")
    if dry_run:
        flags.append("--dry-run")
    if cap is not None:
        flags += ["--cap", str(cap)]

    def one(pair):
        race, role = pair
        proc = subprocess.run(
            [sys.executable, exe, "--root", str(root), "run", race, role]
            + flags,
            capture_output=True, text=True)
        return pair, proc

    print(f"batch: {len(pairs)} pair(s), {jobs} worker(s)")
    failed = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for pair, proc in pool.map(one, pairs):
            race, role = pair
            print("\n" + "#" * 78)
            print(f"# {race}/{role}  exit={proc.returncode}")
            print("#" * 78)
            print(proc.stdout.rstrip())
            if proc.returncode not in (0,):
                print(proc.stderr.rstrip())
                failed.append((f"{race}/{role}", proc.returncode))
            elif "did not reach PASS" in proc.stdout:
                failed.append((f"{race}/{role}", proc.returncode))
    if failed:
        print(f"\nbatch finished with {len(failed)} unfinished pair(s): "
              f"{failed}")
        return 1 if stop_on_fail else 0
    print("\nbatch: every pair reached its stage.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ai_sprite_flow.py")
    ap.add_argument("--root", default=str(ROOT))
    sub = ap.add_subparsers(dest="cmd", required=True)
    rq = sub.add_parser("requests", help="build a request bundle")
    rq.add_argument("race")
    rq.add_argument("role")
    rq.add_argument("--note", default=None,
                    help="correction paragraph folded into prompt.txt")
    br = sub.add_parser("brief",
                        help="write the LLM-authored text description")
    br.add_argument("race")
    br.add_argument("role")
    br.add_argument("--no-llm", action="store_true",
                    help="skip the LLM; write the deterministic brief")
    br.add_argument("--refresh-brief", action="store_true",
                    help="ignore the cached brief and write a fresh one")
    ins = sub.add_parser("inspect",
                         help="pre-asset gate: per-slot presence + style match")
    ins.add_argument("race")
    ins.add_argument("role")
    ins.add_argument("sheet", nargs="?", default=None,
                     help="path to the candidate sheet image "
                          "(default: newest response.png in the bundle dir)")
    rn = sub.add_parser("run",
                        help="end-to-end: brief -> requests -> generate -> "
                             "inspect -> handoff -> analyze")
    rn.add_argument("race")
    rn.add_argument("role")
    rn.add_argument("--no-vision", action="store_true",
                    help="skip every vision step: deterministic brief, no "
                         "visual review, no inspect gate (programmatic checks "
                         "only)")
    rn.add_argument("--cap", type=int, default=None,
                    help="override the generation attempt cap (default 3)")
    rn.add_argument("--dry-run", action="store_true",
                    help="upload + quote only; do not submit or charge")
    rv = sub.add_parser("review", help="score a candidate sheet")
    rv.add_argument("race")
    rv.add_argument("role")
    rv.add_argument("sheet", nargs="?", default=None,
                    help="path to the candidate sheet image "
                         "(default: newest response.png in the bundle dir)")
    rv.add_argument("--no-vision", action="store_true",
                    help="skip the vision-LLM pass (programmatic checks only)")
    rv.add_argument("--vision-on-fail", action="store_true",
                    help="also run the vision pass when the programmatic "
                         "structural check already FAILed (slower; gives a "
                         "visual explanation for a doomed attempt)")
    ho = sub.add_parser("handoff", help="accept a reviewed sheet")
    ho.add_argument("race")
    ho.add_argument("role")
    ho.add_argument("sheet")
    sc = sub.add_parser("selfcheck", help="run reviewer against known sheets")
    sc.add_argument("--vision", action="store_true",
                    help="also run the vision-LLM pass on every gold sheet")
    se = sub.add_parser("see", help="preview a style image or sheet")
    se.add_argument("target", nargs="*", help="race [role] | image path")
    se.add_argument("--vision", action="store_true",
                    help="ask the vision LLM about the image instead of ASCII")
    ge = sub.add_parser("generate",
                        help="POST the request bundle to the image model")
    ge.add_argument("race")
    ge.add_argument("role")
    ge.add_argument("--no-review", action="store_true",
                    help="stop after saving the response, no review pass")
    ge.add_argument("--no-vision", action="store_true",
                    help="review with programmatic checks only; skips the "
                         "vision-LLM pass (and its vision-capability gate)")
    ge.add_argument("--reset", action="store_true",
                    help="clear the attempt counter and correction note first")
    ge.add_argument("--cap", type=int, default=None,
                    help="override the attempt cap (default 3)")
    ge.add_argument("--dry-run", action="store_true",
                    help="upload + quote only; do not submit or charge")
    ge.add_argument("--vision-on-fail", action="store_true",
                    help="also run the vision pass after a programmatic "
                         "structural FAIL (default: skip it, re-prompt from "
                         "the programmatic notes)")
    bt = sub.add_parser("batch",
                        help="run several (race, role) flows concurrently")
    bt.add_argument("pairs", nargs="+",
                    help="one or more race/role pairs, e.g. rebels/shooter "
                         "hive/melee")
    bt.add_argument("--jobs", type=int, default=2,
                    help="parallel workers (capped at 4; default 2)")
    bt.add_argument("--no-vision", action="store_true",
                    help="forwarded to each run: programmatic checks only")
    bt.add_argument("--dry-run", action="store_true",
                    help="forwarded to each run: upload + quote, no submit")
    bt.add_argument("--cap", type=int, default=None,
                    help="forwarded to each run: attempt cap")
    bt.add_argument("--stop-on-fail", action="store_true",
                    help="exit 1 if any pair did not reach its stage")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if args.cmd == "requests":
        return cmd_requests(root, args.race, args.role, note=args.note)
    if args.cmd == "brief":
        return cmd_brief(root, args.race, args.role,
                         use_llm=not args.no_llm,
                         force=args.refresh_brief)
    if args.cmd == "inspect":
        return cmd_inspect(root, args.race, args.role, args.sheet)
    if args.cmd == "run":
        return cmd_run(root, args.race, args.role,
                       vision=not args.no_vision, cap=args.cap,
                       dry_run=args.dry_run)
    if args.cmd == "review":
        return cmd_review(root, args.race, args.role,
                          args.sheet if hasattr(args, "sheet") else None,
                          vision=not args.no_vision,
                          vision_on_fail=args.vision_on_fail)
    if args.cmd == "handoff":
        return cmd_handoff(root, args.race, args.role, args.sheet)
    if args.cmd == "generate":
        return cmd_generate(root, args.race, args.role, not args.no_review,
                            vision=not args.no_vision, reset=args.reset,
                            cap=args.cap, dry_run=args.dry_run,
                            vision_on_fail=args.vision_on_fail)
    if args.cmd == "batch":
        pairs = []
        for raw in args.pairs:
            if "/" not in raw:
                raise SystemExit(f"bad pair {raw!r}: expected race/role")
            race, role = raw.split("/", 1)
            pairs.append((race.strip(), role.strip()))
        return cmd_batch(root, pairs, jobs=args.jobs,
                         vision=not args.no_vision, cap=args.cap,
                         dry_run=args.dry_run,
                         stop_on_fail=args.stop_on_fail)
    if args.cmd == "see":
        return cmd_see(root, *args.target, vision=args.vision)
    return cmd_selfcheck(root, vision=getattr(args, "vision", False))


if __name__ == "__main__":
    raise SystemExit(main())