"""Antigravity (agy) adapter for aiase-harness."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from harness.actions import (
    Action,
    Context,
    CopyTree,
    ManagedBlock,
    MergeJson,
    substitute_runtime_home,
    substitute_runtime_home_in_files,
)
from harness.skills import (
    SKILL_EXCLUDE_NAMES,
    collect_portable_skills,
    read_substituted_agents_rules,
)

NAME = "agy"

_PLUGIN_MANIFEST: dict[str, str] = {
    "name": "aiase-harness",
    "description": "AIASE dual-agent harness skills (installed by aiase-harness)",
}


def _build_plugin_files(ctx: Context, runtime_home_posix: str) -> dict[str, bytes]:
    files: dict[str, bytes] = {
        "plugin.json": (
            json.dumps(_PLUGIN_MANIFEST, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8")
    }
    for skill_name, skill_files in collect_portable_skills(ctx).items():
        for rel_posix, data in skill_files.items():
            files[f"skills/{skill_name}/{rel_posix}"] = data

    if "clinical" in ctx.packs:
        ehr_rule = ctx.repo_root / "packs" / "clinical" / "rules" / "EHR_PROCESSING.md"
        substituted_rule = substitute_runtime_home_in_files(
            {"rules/EHR_PROCESSING.md": ehr_rule.read_bytes()},
            runtime_home_posix,
        )
        files.update(substituted_rule)

    return {k: files[k] for k in sorted(files)}


def detect(ctx: Context) -> bool:
    """Return True if Antigravity config directory exists under ctx.home."""
    return (ctx.home / ".gemini").is_dir()


def plan(ctx: Context) -> list[Action]:
    """Build installation actions for Antigravity (agy)."""
    actions: list[Action] = []
    runtime_home_posix = ctx.runtime_home.as_posix()

    actions.append(
        ManagedBlock(
            dst=ctx.home / ".gemini" / "GEMINI.md",
            text=read_substituted_agents_rules(ctx),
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

    actions.append(
        CopyTree(
            src=ctx.repo_root / "core" / "skills",
            dst=ctx.home / ".gemini" / "config" / "plugins" / "aiase-harness",
            expected_files=_build_plugin_files(ctx, runtime_home_posix),
            exclude_names=SKILL_EXCLUDE_NAMES,
        )
    )

    return actions
