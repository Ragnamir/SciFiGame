#!/usr/bin/env python3
"""Deterministic prompt composition for the vision-first sprite pipeline.

Layer order of the image prompt:

    shared invariant block -> race description -> role description ->
    Anatomy lock (from limb_counts.toml) -> Artistic part (text LLM)

The Anatomy lock is generated in code, never written by the LLM.  The text LLM
also receives the same counts as an explicit constraint so the Artistic part
cannot override them.

Run artifacts are saved, never rewritten by this module.

    python3 asset_pipeline/prompt.py show hive runner --artistic-part part.txt
    python3 asset_pipeline/prompt.py llm hive runner
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from asset_pipeline.limbs import (LimbCount, LimbConfigError, anatomy_block,
                                      resolve_limbs)
except ModuleNotFoundError:  # direct script execution: python3 asset_pipeline/prompt.py
    from limbs import (LimbCount, LimbConfigError, anatomy_block,
                       resolve_limbs)

ROOT = Path(__file__).resolve().parents[1]
STYLE_RELATIVE = Path("refs") / "style origins"
SHARED_PROMPT_RELATIVE = STYLE_RELATIVE / "shared_prompt.md"
RACES_RELATIVE = STYLE_RELATIVE / "races"
ROLES_RELATIVE = STYLE_RELATIVE / "roles"


class PromptCompositionError(ValueError):
    """Raised when a style input needed for composition is missing or invalid."""


def extract_shared_block(text: str) -> str:
    """Return the fenced invariant block from ``shared_prompt.md`` verbatim."""
    start = text.find("```")
    if start == -1:
        raise PromptCompositionError("shared_prompt.md has no fenced prompt block")
    body_start = text.find("\n", start)
    if body_start == -1:
        raise PromptCompositionError("shared_prompt.md has an unterminated fence")
    end = text.find("```", body_start + 1)
    if end == -1:
        raise PromptCompositionError("shared_prompt.md has an unterminated fence")
    block = text[body_start + 1:end].strip("\n")
    if not block.strip():
        raise PromptCompositionError("shared_prompt.md fenced block is empty")
    return block


def load_shared_prompt(shared_prompt_path: Path | str | None = None, *,
                       root: Path | str = ROOT) -> str:
    root = Path(root)
    path = (Path(shared_prompt_path) if shared_prompt_path is not None
            else root / SHARED_PROMPT_RELATIVE)
    if not path.is_absolute():
        path = root / path
    if not path.is_file():
        raise PromptCompositionError(f"shared prompt not found: {path}")
    return extract_shared_block(path.read_text(encoding="utf-8"))


def _read_race_description(race: str, root: Path) -> str:
    path = root / RACES_RELATIVE / race / "style.txt"
    if not path.is_file():
        raise PromptCompositionError(
            f"race description not found for '{race}': {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise PromptCompositionError(f"race description is empty: {path}")
    return text


def _read_role_description(role: str, root: Path) -> str:
    path = root / ROLES_RELATIVE / role / "description.txt"
    if not path.is_file():
        raise PromptCompositionError(
            f"role description not found for '{role}': {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise PromptCompositionError(f"role description is empty: {path}")
    return text


def _anatomy_section(counts: LimbCount) -> str:
    return anatomy_block(counts)


def compose_image_prompt(race: str, role: str, artistic_part: str, *,
                         root: Path | str = ROOT,
                         config_path: Path | str | None = None,
                         shared_prompt_path: Path | str | None = None) -> str:
    """Compose the final image prompt; ``artistic_part`` is the LLM layer."""
    root = Path(root)
    artistic_part = artistic_part.strip()
    if not artistic_part:
        raise PromptCompositionError("artistic part must not be empty")
    counts = resolve_limbs(race, role, config_path=config_path, root=root)
    shared = load_shared_prompt(shared_prompt_path, root=root)
    race_text = _read_race_description(race, root)
    role_text = _read_role_description(role, root)
    return "\n\n".join([
        shared,
        f"Race description — {race}\n\n{race_text}",
        f"Role description — {role}\n\n{role_text}",
        _anatomy_section(counts),
        f"Artistic part\n\n{artistic_part}",
    ]) + "\n"


def llm_constraint(counts: LimbCount) -> str:
    """The required-in-artistic-part constraint given to the text LLM."""
    return "\n".join([
        "Limb-count constraint (authoritative, from limb_counts.toml):",
        f"- The figure has exactly {counts.arms} arm(s) and exactly "
        f"{counts.legs} leg(s) in every living body frame.",
        "- The Artistic part MUST use exactly these counts and must not state "
        "any other arm or leg count.",
        "- If the race description, role description or any other sentence "
        "gives a different count, this constraint wins.",
        "- The dead corpse frame is not limb-count checked.",
        "",
        anatomy_block(counts),
    ])


def compose_llm_prompt(race: str, role: str, *, root: Path | str = ROOT,
                       config_path: Path | str | None = None,
                       shared_prompt_path: Path | str | None = None) -> str:
    """Compose the text-LLM input that asks it to write the Artistic part."""
    root = Path(root)
    counts = resolve_limbs(race, role, config_path=config_path, root=root)
    shared = load_shared_prompt(shared_prompt_path, root=root)
    race_text = _read_race_description(race, root)
    role_text = _read_role_description(role, root)
    return "\n\n".join([
        shared,
        f"Race description — {race}\n\n{race_text}",
        f"Role description — {role}\n\n{role_text}",
        llm_constraint(counts),
        "Write only the Artistic part: one short paragraph describing this "
        "race/role figure. Do not rewrite the shared block or the frame list. "
        "Reflect the exact arm and leg counts above in the Artistic part.",
    ]) + "\n"


def _write_out(path: str, text: str) -> None:
    """Write ``text`` to ``path``, creating its parent directory."""
    out = Path(path)
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    show = sub.add_parser("show", help="compose the final image prompt")
    show.add_argument("race")
    show.add_argument("role")
    show.add_argument("--artistic-part", required=True,
                      help="file with the artistic part, or '-' for stdin")
    show.add_argument("--config", default=None)
    show.add_argument("--shared-prompt", default=None)
    show.add_argument("--out", default=None,
                      help="also write the composed prompt to this file "
                           "(prompt.txt)")

    llm = sub.add_parser("llm", help="print the text-LLM input with limb counts")
    llm.add_argument("race")
    llm.add_argument("role")
    llm.add_argument("--config", default=None)
    llm.add_argument("--shared-prompt", default=None)
    llm.add_argument("--out", default=None,
                     help="also write the composed LLM input to this file")

    args = parser.parse_args(argv)
    try:
        if args.command == "show":
            if args.artistic_part == "-":
                artistic = sys.stdin.read()
            else:
                artistic = Path(args.artistic_part).read_text(encoding="utf-8")
            text = compose_image_prompt(
                args.race, args.role, artistic, config_path=args.config,
                shared_prompt_path=args.shared_prompt)
            if args.out:
                _write_out(args.out, text)
            print(text, end="")
        elif args.command == "llm":
            text = compose_llm_prompt(
                args.race, args.role, config_path=args.config,
                shared_prompt_path=args.shared_prompt)
            if args.out:
                _write_out(args.out, text)
            print(text, end="")
    except (LimbConfigError, PromptCompositionError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
