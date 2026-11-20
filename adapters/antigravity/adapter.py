"""Antigravity (agy) adapter for aiase-harness."""

from __future__ import annotations

import json
from typing import Any

from harness.actions import (
    Action,
    Context,
    ManagedBlock,
    MergeJson,
    substitute_runtime_home,
)

NAME = "agy"


def detect(ctx: Context) -> bool:
    """Return True if Antigravity config directory exists under ctx.home."""
    return (ctx.home / ".gemini").is_dir()


def plan(ctx: Context) -> list[Action]:
    """Build installation actions for Antigravity (agy)."""
    actions: list[Action] = []
    runtime_home_posix = ctx.runtime_home.as_posix()

    agents_rules = (
        (ctx.repo_root / "core" / "rules" / "AGENTS.md")
        .read_text(encoding="utf-8")
        .replace("{{RUNTIME_HOME}}", runtime_home_posix)
    )
    actions.append(
        ManagedBlock(
            dst=ctx.home / ".gemini" / "GEMINI.md",
            text=agents_rules,
        )
    )

    tpl_path = ctx.repo_root / "adapters" / "antigravity" / "hooks.template.json"
    raw_tpl: dict[str, Any] = json.loads(tpl_path.read_text(encoding="utf-8"))
    fragment = substitute_runtime_home(raw_tpl, runtime_home_posix)
    assert isinstance(fragment, dict)

    actions.append(
        MergeJson(
            dst=ctx.home / ".gemini" / "config" / "hooks.json",
            fragment=fragment,
            owner_key="agy-hooks",
            mode="replace_groups",
        )
    )

    return actions
