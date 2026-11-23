"""Shared portable skill and rule collection helpers for adapters."""

from __future__ import annotations

from pathlib import Path

from harness.actions import Context, substitute_runtime_home_in_files
from harness.executor import read_tree_files

CLAUDE_ONLY_SKILLS: frozenset[str] = frozenset({"agy-delegate", "grill-me"})
SKILL_EXCLUDE_NAMES: frozenset[str] = frozenset({"__pycache__", "last_payload.json"})


def _collect_skill_dir(
    skills_root: Path,
    *,
    exclude_skills: frozenset[str] = frozenset(),
) -> dict[str, dict[str, bytes]]:
    collected: dict[str, dict[str, bytes]] = {}
    if not skills_root.is_dir():
        return collected
    for skill_dir in sorted(skills_root.iterdir(), key=lambda p: p.name):
        if (
            not skill_dir.is_dir()
            or skill_dir.name.startswith((".", "_"))
            or skill_dir.name in exclude_skills
        ):
            continue
        collected[skill_dir.name] = read_tree_files(skill_dir, SKILL_EXCLUDE_NAMES)
    return collected


def collect_portable_skills(ctx: Context) -> dict[str, dict[str, bytes]]:
    """Return {skill_name: {rel_posix: bytes}} for portable core and enabled pack skills."""
    runtime_home_posix = ctx.runtime_home.as_posix()
    raw_skills = _collect_skill_dir(
        ctx.repo_root / "core" / "skills",
        exclude_skills=CLAUDE_ONLY_SKILLS,
    )
    if "clinical" in ctx.packs:
        raw_skills.update(_collect_skill_dir(ctx.repo_root / "packs" / "clinical" / "skills"))

    return {
        skill_name: substitute_runtime_home_in_files(raw_skills[skill_name], runtime_home_posix)
        for skill_name in sorted(raw_skills)
    }


def read_substituted_agents_rules(ctx: Context) -> str:
    """Read core/rules/AGENTS.md with {{RUNTIME_HOME}} substituted and LF line endings."""
    text = (ctx.repo_root / "core" / "rules" / "AGENTS.md").read_text(encoding="utf-8")
    return text.replace("\r\n", "\n").replace("{{RUNTIME_HOME}}", ctx.runtime_home.as_posix())
