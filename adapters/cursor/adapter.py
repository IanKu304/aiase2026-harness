"""Cursor adapter for aiase-harness."""

from __future__ import annotations

from harness.actions import Action, Context, WriteFile
from harness.skills import read_substituted_agents_rules

NAME = "cursor"

_HARNESS_HEADER = (
    "---\n"
    "description: AIASE harness global rules (managed by aiase-harness installer)\n"
    "alwaysApply: true\n"
    "---\n"
)

_CLINICAL_HEADER = (
    "---\n"
    "description: Clinical/EHR processing rules (aiase-harness clinical pack)\n"
    "alwaysApply: false\n"
    "---\n"
)


def detect(ctx: Context) -> bool:
    """Return True if Cursor config directory exists under ctx.home."""
    return (ctx.home / ".cursor").is_dir()


def plan(ctx: Context) -> list[Action]:
    """Build installation actions for Cursor user rules."""
    rules_body = read_substituted_agents_rules(ctx).strip()
    harness_mdc = f"{_HARNESS_HEADER}\n{rules_body}\n".encode("utf-8")

    actions: list[Action] = [
        WriteFile(
            dst=ctx.home / ".cursor" / "rules" / "aiase-harness.mdc",
            content=harness_mdc,
        )
    ]

    if "clinical" in ctx.packs:
        ehr_raw = (
            (ctx.repo_root / "packs" / "clinical" / "rules" / "EHR_PROCESSING.md")
            .read_text(encoding="utf-8")
            .replace("\r\n", "\n")
            .replace("{{RUNTIME_HOME}}", ctx.runtime_home.as_posix())
            .strip()
        )
        clinical_mdc = f"{_CLINICAL_HEADER}\n{ehr_raw}\n".encode("utf-8")
        actions.append(
            WriteFile(
                dst=ctx.home / ".cursor" / "rules" / "aiase-clinical.mdc",
                content=clinical_mdc,
            )
        )

    return actions
