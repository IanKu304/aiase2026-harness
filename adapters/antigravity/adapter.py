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
from harness.executor import read_tree_files

NAME = "agy"

_CLAUDE_ONLY_SKILLS: frozenset[str] = frozenset({"agy-delegate", "grill-me"})
_EXCLUDE_NAMES: frozenset[str] = frozenset({"__pycache__", "last_payload.json"})
_PLUGIN_MANIFEST: dict[str, str] = {
    "name": "aiase-harness",
    "description": "AIASE dual-agent harness skills (installed by aiase-harness)",
}


def _collect_skills_into(
    target: dict[str, bytes],
    skills_root: Path,
    *,
    exclude_skills: frozenset[str] = frozenset(),
) -> None:
    if not skills_root.is_dir():
        return
    for skill_dir in sorted(skills_root.iterdir(), key=lambda p: p.name):
        if not skill_dir.is_dir() or skill_dir.name in exclude_skills:
            continue
        for rel_posix, data in read_tree_files(skill_dir, _EXCLUDE_NAMES).items():
            target[f"skills/{skill_dir.name}/{rel_posix}"] = data


def _build_plugin_files(ctx: Context, runtime_home_posix: str) -> dict[str, bytes]:
    raw_files: dict[str, bytes] = {
        "plugin.json": (
            json.dumps(_PLUGIN_MANIFEST, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8")
    }
    _collect_skills_into(
        raw_files,
        ctx.repo_root / "core" / "skills",
        exclude_skills=_CLAUDE_ONLY_SKILLS,
    )
    if "clinical" in ctx.packs:
        _collect_skills_into(
            raw_files,
            ctx.repo_root / "packs" / "clinical" / "skills",
        )
        ehr_rule = ctx.repo_root / "packs" / "clinical" / "rules" / "EHR_PROCESSING.md"
        raw_files["rules/EHR_PROCESSING.md"] = ehr_rule.read_bytes()

    substituted = substitute_runtime_home_in_files(raw_files, runtime_home_posix)
    return {k: substituted[k] for k in sorted(substituted)}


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

    actions.append(
        CopyTree(
            src=ctx.repo_root / "core" / "skills",
            dst=ctx.home / ".gemini" / "config" / "plugins" / "aiase-harness",
            expected_files=_build_plugin_files(ctx, runtime_home_posix),
            exclude_names=_EXCLUDE_NAMES,
        )
    )

    return actions
