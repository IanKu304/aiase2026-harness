#!/usr/bin/env python3
"""
sync_claude_skills.py - Synchronizes A02 skills to ~/.claude/skills.
Applies transformations and overlays per docs/exec-plans/guard_and_sync_contract.md.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SRC = PLUGIN_ROOT / "core" / "skills"
DEFAULT_OVERLAYS = PLUGIN_ROOT / "adapters" / "claude-code" / "overlays"
DEFAULT_DST = Path.home() / ".claude" / "skills"

SKILL_MAP: dict[str, str] = {
    "agentopt-token-router": "agentopt-token-router",
    "aiase-2026-orchestrator": "aiase-2026-orchestrator",
    "caveman-mode": "caveman",
    "harness-consistency-guardian": "harness-consistency-guardian",
    "sprint-contract-auditor": "sprint-contract-auditor",
}


def _reconfigure_io() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def transform_frontmatter_name(text: str, target_name: str) -> str:
    """Updates the 'name:' property in YAML frontmatter if different."""
    if not text.startswith("---"):
        return text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return text
    fm_lines = parts[1].split("\n")
    new_fm_lines: list[str] = []
    for line in fm_lines:
        if re.match(r"^(\s*name\s*:\s*).*$", line):
            new_fm_lines.append(f"name: {target_name}")
        else:
            new_fm_lines.append(line)
    return f"---{chr(10).join(new_fm_lines)}---{parts[2]}"


def apply_overlay(text: str, overlay_text: str) -> str:
    """
    Inserts overlay text after the first empty line following the first line starting with '# '.
    Ensures trailing newline on overlay if missing, followed by an empty line.
    """
    if not overlay_text.endswith("\n"):
        overlay_text += "\n"

    lines = text.split("\n")
    h1_idx = -1
    for i, line in enumerate(lines):
        if line.startswith("# "):
            h1_idx = i
            break

    if h1_idx == -1:
        return text + "\n\n" + overlay_text

    empty_idx = -1
    for i in range(h1_idx + 1, len(lines)):
        if lines[i].strip() == "":
            empty_idx = i
            break

    if empty_idx == -1:
        empty_idx = h1_idx + 1
        lines.insert(empty_idx, "")

    overlay_lines = overlay_text[:-1].split("\n")
    new_lines = lines[: empty_idx + 1] + overlay_lines + [""] + lines[empty_idx + 1 :]
    return "\n".join(new_lines)


def transform_skill_md(
    text: str, target_name: str, overlays_dir: Path | None
) -> str:
    """Transforms SKILL.md by updating frontmatter name and injecting overlay."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = transform_frontmatter_name(text, target_name)

    if overlays_dir is not None and overlays_dir.is_dir():
        overlay_path = overlays_dir / f"{target_name}.md"
        if overlay_path.is_file():
            overlay_text = (
                overlay_path.read_text(encoding="utf-8")
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
            text = apply_overlay(text, overlay_text)

    return text


def build_expected_files(
    src_dir: Path, target_name: str, overlays_dir: Path | None
) -> dict[str, bytes]:
    """Generates the expected dictionary of posix_relpath -> bytes for a skill."""
    expected: dict[str, bytes] = {}
    for p in src_dir.rglob("*"):
        if not p.is_file():
            continue
        rel_posix = p.relative_to(src_dir).as_posix()
        raw = p.read_bytes()
        if p.name == "SKILL.md":
            text = raw.decode("utf-8")
            transformed = transform_skill_md(text, target_name, overlays_dir)
            expected[rel_posix] = transformed.encode("utf-8")
        else:
            try:
                text = raw.decode("utf-8")
                normalized = (
                    text.replace("\r\n", "\n")
                    .replace("\r", "\n")
                    .encode("utf-8")
                )
                expected[rel_posix] = normalized
            except UnicodeDecodeError:
                expected[rel_posix] = raw
    return expected


def scan_existing_files(target_dir: Path) -> dict[str, bytes]:
    """Scans existing files in the target skill directory."""
    existing: dict[str, bytes] = {}
    if not target_dir.is_dir():
        return existing
    for p in target_dir.rglob("*"):
        if not p.is_file():
            continue
        rel_posix = p.relative_to(target_dir).as_posix()
        existing[rel_posix] = p.read_bytes()
    return existing


def main(argv: list[str] | None = None) -> int:
    _reconfigure_io()

    parser = argparse.ArgumentParser(description="Synchronize Claude skills")
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    parser.add_argument("--dst", type=Path, default=DEFAULT_DST)
    parser.add_argument("--overlays", type=Path, default=DEFAULT_OVERLAYS)
    parser.add_argument("--check", action="store_true", default=False)

    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    src = args.src.resolve()
    dst = args.dst.resolve()
    overlays = args.overlays.resolve() if args.overlays is not None else None
    check_mode = args.check

    # Verify that all source skills exist
    for src_name in SKILL_MAP:
        src_skill_dir = src / src_name
        if not src_skill_dir.is_dir():
            print(f"[SYNC-ERROR] missing source: {src_name}")
            sys.stdout.flush()
            return 2

    drifted_skills: list[str] = []

    for src_name, target_name in SKILL_MAP.items():
        src_skill_dir = src / src_name
        target_skill_dir = dst / target_name

        expected = build_expected_files(src_skill_dir, target_name, overlays)
        existing = scan_existing_files(target_skill_dir)

        is_drifted = expected != existing

        if check_mode:
            if is_drifted:
                print(f"[DRIFT] {target_name}")
                drifted_skills.append(target_name)
        else:
            if is_drifted:
                target_skill_dir.mkdir(parents=True, exist_ok=True)
                # Remove stale files
                for rel_posix in sorted(existing.keys(), reverse=True):
                    if rel_posix not in expected:
                        stale_file = target_skill_dir / rel_posix
                        stale_file.unlink(missing_ok=True)
                        parent = stale_file.parent
                        while parent != target_skill_dir:
                            try:
                                parent.rmdir()
                            except OSError:
                                break
                            parent = parent.parent

                # Write expected files
                for rel_posix, data in expected.items():
                    dest_file = target_skill_dir / rel_posix
                    dest_file.parent.mkdir(parents=True, exist_ok=True)
                    if not dest_file.exists() or dest_file.read_bytes() != data:
                        dest_file.write_bytes(data)

                print(f"[SYNC] {target_name} updated")

    sys.stdout.flush()

    if check_mode:
        if drifted_skills:
            return 1
        else:
            print("[SYNC-OK]")
            sys.stdout.flush()
            return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
