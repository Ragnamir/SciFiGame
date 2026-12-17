#!/usr/bin/env python3
"""Deterministic required-asset resolver and baked-manifest writer.

The asset board is the single answer to "which file really ships for this
asset?".  Every asset the game needs is named once in ``game/content/assets.yaml``
as a pair of repo-relative paths:

    <id>:
      formal:   assets/formal/...   # parade art
      fallback: assets/fallback/... # geometric / proto stand-in

Resolution is fixed priority: ``formal`` wins when both exist, else ``fallback``.
An asset with neither path present is a hard error (it stops the bake).

The board is read-only over the tree: it never rewrites or moves art, so the
generators stay the only writers.  It publishes two things:

* a baked manifest ``assets/baked_manifest.json`` that maps every required
  asset id to its resolved path + the source it resolved from.  The bake is
  deterministic (stable ordering) and is what the Java server serves to the
  PixiJS client at runtime;
* a Python dict of the same resolution for the content validator to fold into
  its gate (an asset with no formal and no fallback is a build FAIL).

Path templates carry ``{race}`` (spec race id), ``{role}`` and ``{rcdir}`` (the
asset-directory name, ``swarm`` for spec race ``hive``), from
``contracts/asset_alias.json``.

    python3 game/asset_board.py [--bake] [--json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FALLBACK, FORMAL = "fallback", "formal"
# Sentinel fallback for audio: the sound is synthesized at runtime by
# ``client/src/audio.js`` (oscillator/noise), so it is always present and a
# missing formal ``.wav`` never stops the bake (TBD-20).
PROCEDURAL = "procedural"


def load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def race_dirs() -> dict[str, str]:
    """spec race id -> asset directory name (hive -> swarm)."""
    alias = load_json(ROOT / "contracts" / "asset_alias.json")
    return alias["races"]["asset_directories"]


def expand(template: str, race: str, role: str,
           extra: dict[str, str] | None = None) -> str:
    rcdir = race_dirs().get(race, race)
    out = (template
           .replace("{race}", race)
           .replace("{role}", role)
           .replace("{rcdir}", rcdir))
    for key, value in (extra or {}).items():
        out = out.replace("{" + key + "}", str(value))
    return out


def resolve_pair(root: Path, pair: dict, race: str, role: str,
                 extra: dict[str, str] | None = None) -> dict:
    """Pick formal-over-fallback for one required asset.

    ``pair`` holds ``formal`` and/or ``fallback`` (may carry placeholders such
    as ``{race}``/``{role}``/``{rcdir}``, filled from the args, plus ids in
    ``extra``).  Never raises on a missing file: missing art is reported, not
    assumed.
    """
    chosen = None
    source = None
    for candidate, field in ((FORMAL, "formal"), (FALLBACK, "fallback")):
        template = pair.get(field)
        if not template:
            continue
        rel = expand(str(template), race, role, extra)
        exists = (root / rel).exists()
        if exists and chosen is None:
            chosen, source = rel, candidate
    return {"path": chosen, "source": source,
            "formal": pair.get("formal"), "fallback": pair.get("fallback")}


def _static_assets(spec: dict) -> list[tuple[str, str, dict]]:
    """(asset_id, kind, pair) for the whole-asset categories in assets.yaml."""
    out = []
    for group, entries in (spec.get("assets") or {}).items():
        if not isinstance(entries, dict):
            continue
        for aid, pair in entries.items():
            if isinstance(pair, dict):
                out.append((aid, group, pair))
    return out

def _sound_assets(spec: dict, root: Path, record) -> None:
    """Resolve one entry per declared sound id (``sounds:`` in assets.yaml).

    A sound is an event-driven SFX id.  Its ``fallback`` is the sentinel
    ``procedural`` (synthesized at runtime), so it is always present; a formal
    ``.wav`` is optional and wins when it exists.  This keeps the bake green
    while formal audio is still TBD (TBD-20).
    """
    sounds = spec.get("sounds") or {}
    ids = sounds.get("ids") or {}
    for sid, pair in ids.items():
        if not isinstance(pair, dict):
            continue
        formal = pair.get("formal")
        formal_path = None
        source = PROCEDURAL
        if formal:
            rel = expand(str(formal), "", "", {})
            if (root / rel).exists():
                formal_path, source = rel, FORMAL
        # Procedural synthesis is the guaranteed fallback; it never needs a file.
        path_map = {"fallback": PROCEDURAL}
        if formal_path is not None:
            path_map["path"] = formal_path
        record("sounds/" + sid, path_map, source)


def _fx_assets(spec: dict, build: dict, root: Path,
               record) -> None:
    """Resolve one sheet per enabled FX effect id (build.yaml fx.enabled).

    FX has no geometric fallback, so a sheet resolves when its whole formal
    layout is present, else it is a missing asset.
    """
    fx_spec = spec.get("fx") or {}
    layout = fx_spec.get("layout") or {}
    enabled = (build.get("fx") or {}).get("enabled")
    if not isinstance(enabled, list):
        return
    for fx_id in enabled:
        if not isinstance(fx_id, str) or not fx_id.strip():
            continue
        aid = f"fx/{fx_id}"
        extra = {"id": fx_id}
        path_map = {}
        all_present = True
        for label, pair_tpl in layout.items():
            pair = pair_tpl or {}
            resolved = resolve_pair(root, pair, "", "", extra)
            # The chosen branch per file; formal wins over fallback.
            rel = expand(str(resolved["path"]), "", "", extra) \
                if resolved["path"] else None
            ok = rel is not None and (root / rel).exists()
            all_present = all_present and ok
            path_map[label] = rel
        record(aid, path_map,
               "formal" if all_present and path_map else None)


def bake(spec: dict, build: dict, root: Path = ROOT) -> dict:
    """Resolve every required asset id -> {path, source, present}.

    Static whole-asset categories come from assets.yaml; enemy roles come from
    build.yaml (races_enabled + per-race roles_enabled) so the board always
    matches what the game ships; FX effects come from build.yaml fx.enabled.
    """

    result = {"ok": True, "missing": [], "resolution": {}}

    def record(aid: str, path_map: dict, source) -> None:
        present = True
        missing_here = []
        for rel in path_map.values():
            if rel == PROCEDURAL:
                continue  # synthesized at runtime; always present
            if rel is None or not (root / rel).exists():
                present = False
                missing_here.append(rel)
        result["resolution"][aid] = {
            "path": path_map, "source": source, "present": bool(present),
        }
        if not present:
            result["ok"] = False
            result["missing"].append(aid)

    # 1) static whole-asset categories
    for aid, kind, pair in _static_assets(spec):
        resolved = resolve_pair(root, pair, "", "", {})
        record(kind + "/" + aid, {"path": resolved["path"]}, resolved["source"])

    # 2) per-role enemy art from build.yaml
    enemy_cfg = build.get("enemies") or {}
    race_list = enemy_cfg.get("races_enabled") or []
    enemies_spec = spec.get("enemies") or {}
    for race in race_list:
        per_race = (enemy_cfg.get("per_race") or {}).get(race) or {}
        enabled = per_race.get("roles_enabled") or enemies_spec.get("roles") or []
        if not isinstance(enabled, list):
            enabled = []
        for role in enabled:
            aid = f"enemies/{race}/{role}"
            roots_spec = enemies_spec.get("roots") or {}
            layout = enemies_spec.get("layout") or {}
            # A role's sheet is ONE asset: parts + palette + anchors form a
            # coherent set from the same tree.  A stub "formal" dir without a
            # finished sheet must not shadow the real fallback sheet, so a role
            # resolves formal only when that branch is complete (layout files
            # AND the combos/bodies the role actually plays), else fallback
            # wholesale.  Neither complete -> missing -> build error.
            declared = load_role_sprites(root, race, role)
            role_dir, source = _pick_role_dir(root, roots_spec, layout, race, role,
                                              declared.get("combos"),
                                              declared.get("bodies"))
            looking = {
                "role_dir": role_dir,
                "parts_dir": _sub_layout(role_dir, layout.get("parts_dir")),
                "palette": _sub_layout(role_dir, layout.get("palette")),
                "anchors": _sub_layout(role_dir, layout.get("anchors")),
            }
            record(aid, looking, source)

    # 3) per-effect FX art from build.yaml fx.enabled
    _fx_assets(spec, build, root, record)

    # 4) event-driven sound ids (procedural fallback, optional formal .wav)
    _sound_assets(spec, root, record)

    return result


def _pick_role_dir(root: Path, roots_spec: dict, layout: dict, race: str,
                   role: str, combos: list[dict] | None = None,
                   bodies: list[str] | None = None) -> tuple[str | None, str | None]:
    """Choose the role's sheet directory: formal if complete, else fallback.

    A branch is "complete" when the role dir holds the files the layout demands
    (parts dir, palette, anchors) AND, when the caller knows the role's combos
    and bodies, the parts those combos reference.  Returns (role_dir, source)
    or (None, None) when neither branch is complete.
    """
    if roots_spec is None:
        roots_spec = {}
    for field in (FORMAL, FALLBACK):
        root_tpl = roots_spec.get(field)
        if not root_tpl:
            continue
        role_dir = expand(str(root_tpl), race, role)
        required = [layout.get(k) for k in ("parts_dir", "palette", "anchors")]
        if all(_sub_layout(role_dir, t) and (root / _sub_layout(role_dir, t)).exists()
               for t in required):
            parts_dir = root / _sub_layout(role_dir, layout.get("parts_dir"))
            if _combo_parts_present(parts_dir, combos) and \
               _body_parts_present(parts_dir, bodies):
                return role_dir, field
    return None, None


def _combo_parts_present(parts_dir: Path, combos: list[dict] | None) -> bool:
    if not combos:
        return True
    for combo in combos:
        for key in ("helmet", "weapon"):
            pid = (combo or {}).get(key)
            if not pid:
                continue
            if not (parts_dir / f"{pid}.png").is_file() and \
               not (parts_dir / f"body_{pid}.png").is_file():
                return False
    return True


def _body_parts_present(parts_dir: Path, bodies: list[str] | None) -> bool:
    if not bodies:
        return True
    for body in bodies:
        if not (parts_dir / f"{body}.png").is_file() and \
           not (parts_dir / f"body_{body}.png").is_file():
            return False
    return True


def _sub_layout(role_dir: str | None, template) -> str | None:
    """Fill the role dir into a layout subpath (``<dir>/parts``, ...)."""
    if not template or not role_dir:
        return None
    return str(template).replace("<dir>", role_dir)


def load_role_sprites(root: Path, race: str, role: str) -> dict:
    """(combos, bodies) a role yaml declares, for sheet-completeness checks."""
    path = root / "game" / "content" / "races" / race / f"{role}.yaml"
    if not path.is_file():
        return {}
    data = load_yaml(path)
    sprites = (data or {}).get("sprites") or {}
    combos = sprites.get("combos") or []
    bodies = sprites.get("bodies") or []
    if not isinstance(combos, list):
        combos = []
    if not isinstance(bodies, list):
        bodies = []
    return {"combos": combos, "bodies": bodies}


def role_sheet(root: Path, race: str, role: str,
               spec: dict | None = None) -> dict | None:
    """Resolve a role's sheet as a unit, formal -> fallback.

    Returns the role's concrete paths (role_dir, parts_dir, palette, anchors)
    plus the source tree it resolved from, or None when neither a formal nor a
    fallback sheet is complete.  Used by the content validator so a role yaml
    may name the formal path while the board decides what actually ships.
    """
    spec = spec or load_yaml(root / "game" / "content" / "assets.yaml")
    enemies_spec = spec.get("enemies") or {}
    roots_spec = enemies_spec.get("roots") or {}
    layout = enemies_spec.get("layout") or {}
    declared = load_role_sprites(root, race, role)
    role_dir, source = _pick_role_dir(root, roots_spec, layout, race, role,
                                      declared.get("combos"),
                                      declared.get("bodies"))
    if role_dir is None:
        return None
    return {
        "role_dir": role_dir,
        "source": source,
        "parts_dir": _sub_layout(role_dir, layout.get("parts_dir")),
        "palette": _sub_layout(role_dir, layout.get("palette")),
        "anchors": _sub_layout(role_dir, layout.get("anchors")),
    }


def _sounds_doc(spec: dict, result: dict) -> dict:
    """Event->sound map + per-id tier resolution for the client runtime.

    The client (``client/src/audio.js``) reads this the same way it reads the
    art tiers: formal wins over the procedural fallback.  Every id carries the
    ``source`` it resolved from so the client can prefer a formal ``.wav`` URL
    when one shipped and synthesise otherwise.
    """
    sounds = spec.get("sounds") or {}
    events = {}
    for kind, sid in (sounds.get("events") or {}).items():
        events[str(kind)] = sid
    ids = {}
    for sid, rec in (result.get("resolution") or {}).items():
        if not sid.startswith("sounds/"):
            continue
        short = sid.split("/", 1)[1]
        ids[short] = {
            "formal": rec["path"].get("path"),
            "fallback": PROCEDURAL,
            "source": rec.get("source"),
            "present": rec.get("present", True),
        }
    return {"events": events, "ids": ids}


def write_bake(root: Path = ROOT) -> Path:
    spec = load_yaml(root / "game" / "content" / "assets.yaml")
    build = load_yaml(root / "game" / "content" / "build.yaml")
    result = bake(spec, build, root)
    doc = {
        "version": 1,
        "generator": "game/asset_board.py",
        "note": "formal wins over fallback; an id with none is a build error.",
        "ok": result["ok"],
        "missing": sorted(result["missing"]),
        "assets": result["resolution"],
        "sounds": _sounds_doc(spec, result),
    }
    out = root / "assets" / "baked_manifest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2, sort_keys=True), encoding="utf-8")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bake", action="store_true",
                    help="write assets/baked_manifest.json and exit")
    ap.add_argument("--json", action="store_true",
                    help="print the resolved manifest as JSON")
    args = ap.parse_args(argv)

    spec = load_yaml(ROOT / "game" / "content" / "assets.yaml")
    build = load_yaml(ROOT / "game" / "content" / "build.yaml")
    result = bake(spec, build)

    if args.bake:
        out = write_bake()
        print(f"baked: {out.relative_to(ROOT)}  ok={result['ok']} "
              f"missing={len(result['missing'])}")
        return 0 if result["ok"] else 1

    if args.json:
        print(json.dumps(result["resolution"], indent=2, sort_keys=True))
        return 0

    print("=" * 60)
    print("ASSET BOARD  (required-asset presence)")
    print("=" * 60)
    good = sum(1 for r in result["resolution"].values() if r.get("present"))
    total = len(result["resolution"])
    print(f"resolved : {good}/{total} present")
    for aid in sorted(result["resolution"]):
        rec = result["resolution"][aid]
        tag = "ok " if rec.get("present") else "MISSING"
        src = rec.get("source") or "-"
        print(f"  [{tag}] {aid:<30} source={src}")
    if result["missing"]:
        print("missing  : " + ", ".join(sorted(result["missing"])))
    print("RESULT   : " + ("PASS" if result["ok"] else "FAIL"))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())