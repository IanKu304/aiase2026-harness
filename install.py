#!/usr/bin/env python3
"""One-click installer for aiase-harness (Claude Code + Antigravity)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from harness.actions import Action, Context, CopyFile, CopyTree
from harness.detect import KNOWN_AGENTS, load_adapters
from harness.executor import (
    ExecutionRollbackError,
    execute_actions,
    plan_changes,
    uninstall_from_manifest,
)

KNOWN_PACKS: frozenset[str] = frozenset({"clinical"})

AGENT_CAPABILITY_SUMMARY: dict[str, str] = {
    "claude": "rules + skills + PreToolUse hooks/deny",
    "agy": "rules + skills + PreToolUse hooks.json",
    "codex": "rules + skills (rules-only guard)",
    "cursor": "rules (rules-only guard)",
    "hermes": "SOUL.md + skills (rules-only guard)",
}


def _is_interactive_tty() -> bool:
    if sys.stdin is None or sys.stdin.closed:
        return False
    try:
        if not sys.stdin.isatty():
            return False
    except (AttributeError, ValueError, OSError):
        return False
    if os.name == "nt":
        try:
            import ctypes
            import msvcrt

            handle = msvcrt.get_osfhandle(sys.stdin.fileno())
            mode = ctypes.c_uint32()
            return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))
        except (OSError, ValueError, AttributeError):
            return False
    return True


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


def _parse_agents(raw: str) -> tuple[bool, list[str]]:
    val = raw.strip()
    if val == "auto":
        return True, list(KNOWN_AGENTS)
    items = [part.strip() for part in val.split(",") if part.strip()]
    if not items:
        raise ValueError("Empty --agents specification")
    unknown = [a for a in items if a not in KNOWN_AGENTS]
    if unknown:
        raise ValueError(f"Unknown agent(s): {', '.join(unknown)}")
    # Preserve unique order
    seen: list[str] = []
    for item in items:
        if item not in seen:
            seen.append(item)
    return False, seen


def _parse_packs(raw: str | None) -> tuple[str, ...]:
    if raw is None or not raw.strip():
        return ()
    items = [part.strip() for part in raw.split(",") if part.strip()]
    if not items:
        raise ValueError("Empty --packs specification")
    unknown = [p for p in items if p not in KNOWN_PACKS]
    if unknown:
        raise ValueError(f"Unknown pack(s): {', '.join(unknown)}")
    return tuple(dict.fromkeys(items))


def _build_runtime_actions(ctx: Context) -> tuple[list[Action], list[str]]:
    actions: list[Action] = []
    warnings: list[str] = []

    actions.append(
        CopyTree(
            src=ctx.repo_root / "core" / "guards",
            dst=ctx.runtime_home / "guards",
            exclude_names=frozenset({"__pycache__", "last_payload.json"}),
            preserve_dst_names=frozenset({"sensitive_workspaces.json"}),
        )
    )
    actions.append(
        CopyFile(
            src=ctx.repo_root / "core" / "scripts" / "agy_guard.py",
            dst=ctx.runtime_home / "scripts" / "agy_guard.py",
        )
    )
    actions.append(
        CopyFile(
            src=ctx.repo_root / "core" / "scripts" / "harness_check.py",
            dst=ctx.runtime_home / "scripts" / "harness_check.py",
        )
    )

    sensitive_src = ctx.local_dir / "sensitive_workspaces.json"
    if sensitive_src.is_file():
        actions.append(
            CopyFile(
                src=sensitive_src,
                dst=ctx.runtime_home / "guards" / "sensitive_workspaces.json",
            )
        )
    else:
        warnings.append(
            "[WARN] sensitive_workspaces.json not found in local dir; "
            "readonly_guard will have no sensitive projects"
        )

    return actions, warnings


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install or uninstall aiase-harness rules, skills, and guards."
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=Path.home(),
        help="Target user home directory (default: current user home).",
    )
    parser.add_argument(
        "--local-dir",
        type=Path,
        default=None,
        help="Directory containing local config such as sensitive_workspaces.json.",
    )
    parser.add_argument(
        "--agents",
        type=str,
        default="auto",
        help="Comma-separated agents to install (claude,agy,codex,cursor,hermes) or 'auto'.",
    )
    parser.add_argument(
        "--packs",
        type=str,
        default=None,
        help="Optional comma-separated domain packs (e.g. clinical).",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        default=False,
        help="Run non-interactively without confirmation prompt.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Show planned actions and change count without writing any files.",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        default=False,
        help="Restore pre-install state from manifest and remove runtime home.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    _reconfigure_io()
    repo_root = Path(__file__).resolve().parent
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        is_auto, requested_agents = _parse_agents(args.agents)
        packs = _parse_packs(args.packs)
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    if not args.yes and not _is_interactive_tty():
        print("[ERROR] use --yes for non-interactive install")
        return 2

    home = args.home.resolve()
    local_dir = (args.local_dir if args.local_dir is not None else repo_root / "local").resolve()
    ctx = Context(
        repo_root=repo_root,
        home=home,
        runtime_home=home / ".aiase-harness",
        local_dir=local_dir,
        packs=packs,
    )

    if args.uninstall:
        if not args.yes:
            try:
                reply = input("Uninstall aiase-harness and restore backups? [y/N]: ").strip().lower()
            except KeyboardInterrupt:
                print("[ERROR] interrupted by user", file=sys.stderr)
                return 130
            if reply not in ("y", "yes"):
                print("[SUMMARY] 0 changes")
                return 0
        try:
            changes = uninstall_from_manifest(ctx)
        except (ValueError, OSError) as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1
        print(f"[SUMMARY] {changes} changes")
        return 0

    warnings: list[str] = []
    for pack in packs:
        if pack == "clinical":
            warnings.append(
                "[WARN] pack 'clinical': only skills and rules are installed; data_gateway not implemented"
            )

    adapters = load_adapters(repo_root)
    selected_agents: list[str] = []
    skipped_agents: list[str] = []

    if is_auto:
        for name in KNOWN_AGENTS:
            if adapters[name].detect(ctx):
                selected_agents.append(name)
            else:
                skipped_agents.append(name)
    else:
        for name in requested_agents:
            selected_agents.append(name)

    actions, runtime_warnings = _build_runtime_actions(ctx)
    warnings.extend(runtime_warnings)

    for name in selected_agents:
        actions.extend(adapters[name].plan(ctx))

    if args.dry_run:
        planned_changes, merge_warnings = plan_changes(actions, ctx=ctx)
        warnings.extend(merge_warnings)
        for w in warnings:
            print(w)
        for name in KNOWN_AGENTS:
            if name in selected_agents:
                print(f"[{name}] would install")
            elif is_auto or name in skipped_agents:
                print(f"[{name}] skipped (not detected)")
        print(f"[PLAN] {len(actions)} actions")
        print(f"[SUMMARY] {planned_changes} changes")
        return 0

    if not args.yes:
        planned_changes, _ = plan_changes(actions)
        print(f"[PLAN] {len(actions)} actions ({planned_changes} changes)")
        try:
            reply = input("Proceed with installation? [y/N]: ").strip().lower()
        except EOFError:
            print("[ERROR] use --yes for non-interactive install")
            return 2
        except KeyboardInterrupt:
            print("[ERROR] interrupted by user", file=sys.stderr)
            return 130
        if reply not in ("y", "yes"):
            print("[SUMMARY] 0 changes")
            return 0

    try:
        changes, exec_warnings = execute_actions(ctx, actions)
    except ExecutionRollbackError as err:
        for w in warnings + err.warnings:
            print(w)
        print(f"[ROLLBACK] {err.reverted_count} actions reverted")
        for failed_path, reason in err.rollback_failures:
            print(f"[ERROR] rollback failed for {failed_path}: {reason}", file=sys.stderr)
        if isinstance(err.cause, KeyboardInterrupt):
            print("[ERROR] interrupted by user", file=sys.stderr)
            return 130
        print(f"[ERROR] {err.cause}", file=sys.stderr)
        return 1
    except (ValueError, OSError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    warnings.extend(exec_warnings)
    for w in warnings:
        print(w)

    for name in KNOWN_AGENTS:
        if name in selected_agents:
            print(f"[{name}] installed")
        elif is_auto or name in skipped_agents:
            print(f"[{name}] skipped (not detected)")

    print(f"[SUMMARY] {changes} changes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
