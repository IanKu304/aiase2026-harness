"""Hermes Agent adapter for aiase-harness."""

from __future__ import annotations

from pathlib import Path

from harness.actions import Action, Context, CopyTree, ManagedBlock
from harness.skills import (
    SKILL_EXCLUDE_NAMES,
    collect_portable_skills,
    read_substituted_agents_rules,
)

NAME = "hermes"


def _find_hermes_home(home: Path) -> Path | None:
    for rel in (".hermes", "AppData/Local/hermes"):
        candidate = home / rel
        if candidate.is_dir():
            return candidate
    return None


def detect(ctx: Context) -> bool:
    """Return True if a Hermes home directory exists under ctx.home."""
    return _find_hermes_home(ctx.home) is not None


def plan(ctx: Context) -> list[Action]:
    """Build installation actions for Hermes Agent."""
    hermes_home = _find_hermes_home(ctx.home) or (ctx.home / ".hermes")

    flattened_skills: dict[str, bytes] = {}
    for skill_name, skill_files in collect_portable_skills(ctx).items():
        for rel_posix, data in skill_files.items():
            flattened_skills[f"{skill_name}/{rel_posix}"] = data

    return [
        ManagedBlock(
            dst=hermes_home / "SOUL.md",
            text=read_substituted_agents_rules(ctx),
        ),
        CopyTree(
            src=ctx.repo_root / "core" / "skills",
            dst=hermes_home / "skills" / "aiase-harness",
            expected_files=flattened_skills,
            exclude_names=SKILL_EXCLUDE_NAMES,
        ),
    ]
