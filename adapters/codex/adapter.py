"""OpenAI Codex CLI adapter for aiase-harness."""

from __future__ import annotations

from harness.actions import Action, Context, CopyTree, ManagedBlock
from harness.skills import (
    SKILL_EXCLUDE_NAMES,
    collect_portable_skills,
    read_substituted_agents_rules,
)

NAME = "codex"


def detect(ctx: Context) -> bool:
    """Return True if Codex config directory exists under ctx.home."""
    return (ctx.home / ".codex").is_dir()


def plan(ctx: Context) -> list[Action]:
    """Build installation actions for Codex CLI."""
    actions: list[Action] = [
        ManagedBlock(
            dst=ctx.home / ".codex" / "AGENTS.md",
            text=read_substituted_agents_rules(ctx),
        )
    ]

    for skill_name, skill_files in collect_portable_skills(ctx).items():
        actions.append(
            CopyTree(
                src=ctx.repo_root / "core" / "skills",
                dst=ctx.home / ".agents" / "skills" / skill_name,
                expected_files=skill_files,
                exclude_names=SKILL_EXCLUDE_NAMES,
            )
        )

    return actions
