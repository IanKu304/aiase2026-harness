"""Claude Code adapter for aiase-harness."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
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

NAME = "claude"


def _load_sync_skills(repo_root: Path) -> ModuleType:
    module_name = "aiase_core_sync_skills"
    if module_name in sys.modules:
        return sys.modules[module_name]
    sync_path = repo_root / "core" / "scripts" / "sync_skills.py"
    spec = importlib.util.spec_from_file_location(module_name, sync_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load sync_skills from {sync_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def detect(ctx: Context) -> bool:
    """Return True if Claude Code config directory exists under ctx.home."""
    return (ctx.home / ".claude").is_dir()


def plan(ctx: Context) -> list[Action]:
    """Build installation actions for Claude Code."""
    actions: list[Action] = []
    runtime_home_posix = ctx.runtime_home.as_posix()

    claude_rules = (
        (ctx.repo_root / "core" / "rules" / "CLAUDE.global.md")
        .read_text(encoding="utf-8")
        .replace("{{RUNTIME_HOME}}", runtime_home_posix)
    )
    actions.append(
        ManagedBlock(
            dst=ctx.home / ".claude" / "CLAUDE.md",
            text=claude_rules,
        )
    )

    sync_skills = _load_sync_skills(ctx.repo_root)
    overlays_dir = ctx.repo_root / "adapters" / "claude-code" / "overlays"
    skill_map: dict[str, str] = sync_skills.SKILL_MAP
    skill_roots = [ctx.repo_root / "core" / "skills"]
    if "clinical" in ctx.packs:
        skill_roots.append(ctx.repo_root / "packs" / "clinical" / "skills")

    for skills_src_root in skill_roots:
        if not skills_src_root.is_dir():
            continue
        for skill_dir in sorted(skills_src_root.iterdir(), key=lambda p: p.name):
            if not skill_dir.is_dir() or skill_dir.name.startswith((".", "_")):
                continue
            target_name = skill_map.get(skill_dir.name, skill_dir.name)
            expected_files = substitute_runtime_home_in_files(
                sync_skills.build_expected_files(skill_dir, target_name, overlays_dir),
                runtime_home_posix,
            )
            actions.append(
                CopyTree(
                    src=skill_dir,
                    dst=ctx.home / ".claude" / "skills" / target_name,
                    expected_files=expected_files,
                )
            )

    fragment_path = ctx.repo_root / "adapters" / "claude-code" / "settings.fragment.json"
    raw_fragment: dict[str, Any] = json.loads(fragment_path.read_text(encoding="utf-8"))
    fragment = substitute_runtime_home(raw_fragment, runtime_home_posix)
    assert isinstance(fragment, dict)

    actions.append(
        MergeJson(
            dst=ctx.home / ".claude" / "settings.json",
            fragment=fragment,
            owner_key="claude-settings",
            mode="claude_settings",
            home=ctx.home,
        )
    )

    return actions
