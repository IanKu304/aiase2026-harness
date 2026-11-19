"""Action executor, dry-run planner, rollback, and uninstall for aiase-harness."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness.actions import Action, Context, CopyFile, CopyTree, ManagedBlock, MergeJson
from harness.manifest import (
    backup_target_once,
    get_repo_commit,
    load_manifest,
    sha256_bytes,
    sha256_tree,
    write_manifest_if_changed,
)
from harness.merge import apply_managed_block, merge_claude_settings, merge_replace_groups


@dataclass
class _UndoEntry:
    dst: Path
    existed_before_run: bool
    is_dir: bool
    prev_bytes: bytes | None
    prev_tree: dict[str, bytes] | None
    created_backup: Path | None


class ExecutionRollbackError(RuntimeError):
    """Raised when execution fails and rollback has completed."""

    def __init__(self, reverted_count: int, warnings: list[str], cause: Exception) -> None:
        super().__init__(str(cause))
        self.reverted_count = reverted_count
        self.warnings = warnings
        self.cause = cause


def read_tree_files(root: Path, exclude_names: frozenset[str] = frozenset()) -> dict[str, bytes]:
    """Read all files under root as {posix_relpath: bytes}, excluding specified path parts."""
    files: dict[str, bytes] = {}
    if not root.is_dir():
        return files
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in exclude_names for part in rel.parts):
            continue
        files[rel.as_posix()] = p.read_bytes()
    return files


def _assert_under_home(dst: Path, home: Path) -> None:
    """Ensure every write target is strictly inside Context.home."""
    dst_res = dst.resolve()
    home_res = home.resolve()
    try:
        dst_res.relative_to(home_res)
    except ValueError as exc:
        raise ValueError(f"Refusing to write outside --home ({home_res}): {dst_res}") from exc


def _cleanup_empty_parents(path: Path, home: Path) -> None:
    """Remove empty parent directories up to (not including) home or agent roots."""
    protected = {
        home.resolve(),
        (home / ".claude").resolve(),
        (home / ".gemini").resolve(),
    }
    parent = path.parent.resolve()
    while parent not in protected:
        try:
            parent.relative_to(home.resolve())
        except ValueError:
            break
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent.resolve()


def _compute_action_result(
    action: Action,
) -> tuple[int, bytes | dict[str, bytes], list[str], str]:
    """Compute (change_count, desired_content, warnings, sha256_digest) without writing."""
    if isinstance(action, CopyFile):
        desired = action.src.read_bytes()
        existing = action.dst.read_bytes() if action.dst.is_file() else None
        changed = 0 if existing == desired else 1
        return changed, desired, [], sha256_bytes(desired)

    if isinstance(action, CopyTree):
        desired_tree = (
            action.expected_files
            if action.expected_files is not None
            else read_tree_files(action.src, action.exclude_names)
        )
        existing_tree = read_tree_files(action.dst) if action.dst.is_dir() else {}
        to_write = [k for k, v in desired_tree.items() if existing_tree.get(k) != v]
        stale = [
            k
            for k in existing_tree
            if k not in desired_tree and k not in action.preserve_dst_names
        ]
        changed = len(to_write) + len(stale)
        return changed, desired_tree, [], sha256_tree(desired_tree)

    if isinstance(action, MergeJson):
        existing_data: dict[str, Any] = {}
        existing_bytes: bytes | None = None
        if action.dst.is_file():
            existing_bytes = action.dst.read_bytes()
            parsed = json.loads(existing_bytes.decode("utf-8"))
            if isinstance(parsed, dict):
                existing_data = parsed

        if action.mode == "claude_settings":
            merged, warnings = merge_claude_settings(
                existing_data, action.fragment, home=action.home
            )
        else:
            merged, warnings = merge_replace_groups(existing_data, action.fragment)

        desired_text = json.dumps(merged, indent=2, ensure_ascii=False) + "\n"
        desired_bytes = desired_text.replace("\r\n", "\n").encode("utf-8")
        changed = 0 if existing_bytes == desired_bytes else 1
        return changed, desired_bytes, warnings, sha256_bytes(desired_bytes)

    if isinstance(action, ManagedBlock):
        existing_bytes = action.dst.read_bytes() if action.dst.is_file() else None
        desired_bytes = apply_managed_block(existing_bytes, action.text)
        changed = 0 if existing_bytes == desired_bytes else 1
        return changed, desired_bytes, [], sha256_bytes(desired_bytes)

    raise TypeError(f"Unsupported action type: {type(action)!r}")


def _apply_bytes_write(dst: Path, data: bytes) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)


def _apply_tree_write(
    dst: Path,
    desired_tree: dict[str, bytes],
    preserve_dst_names: frozenset[str],
) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    existing_tree = read_tree_files(dst)
    for rel_posix in sorted(existing_tree.keys(), reverse=True):
        if rel_posix not in desired_tree and rel_posix not in preserve_dst_names:
            stale_path = dst / rel_posix
            stale_path.unlink(missing_ok=True)
            parent = stale_path.parent
            while parent != dst:
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent

    for rel_posix, data in sorted(desired_tree.items()):
        target = dst / rel_posix
        if not target.is_file() or target.read_bytes() != data:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


def _restore_undo_entry(entry: _UndoEntry, home: Path) -> None:
    if not entry.existed_before_run:
        if entry.dst.is_dir():
            shutil.rmtree(entry.dst)
        elif entry.dst.is_file():
            entry.dst.unlink()
        _cleanup_empty_parents(entry.dst, home)
    elif entry.is_dir and entry.prev_tree is not None:
        if entry.dst.is_dir():
            shutil.rmtree(entry.dst)
        entry.dst.mkdir(parents=True, exist_ok=True)
        for rel_posix, data in entry.prev_tree.items():
            p = entry.dst / rel_posix
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    elif not entry.is_dir and entry.prev_bytes is not None:
        entry.dst.parent.mkdir(parents=True, exist_ok=True)
        entry.dst.write_bytes(entry.prev_bytes)

    if entry.created_backup is not None and entry.created_backup.exists():
        if entry.created_backup.is_dir():
            shutil.rmtree(entry.created_backup)
        elif entry.created_backup.is_file():
            entry.created_backup.unlink()
        _cleanup_empty_parents(entry.created_backup, home)


def plan_changes(actions: list[Action]) -> tuple[int, list[str]]:
    """Compute total file changes and warnings for dry-run without touching disk."""
    total_changes = 0
    all_warnings: list[str] = []
    for action in actions:
        changed, _, warnings, _ = _compute_action_result(action)
        total_changes += changed
        all_warnings.extend(warnings)
    return total_changes, all_warnings


def execute_actions(ctx: Context, actions: list[Action]) -> tuple[int, list[str]]:
    """Execute all planned actions with backup, manifest recording, and rollback on failure."""
    fail_at_raw = os.environ.get("AIASE_HARNESS_FAIL_AT", "").strip()
    fail_at: int | None = int(fail_at_raw) if fail_at_raw else None

    runtime_home_existed = ctx.runtime_home.exists()
    backups_dir = ctx.runtime_home / "backups"
    backups_existed = backups_dir.exists()
    manifest_path = ctx.runtime_home / "manifest.json"
    existing_manifest = load_manifest(manifest_path)
    existing_items_by_dst: dict[str, dict[str, Any]] = {}
    if existing_manifest is not None:
        for item in existing_manifest.get("items", []):
            if isinstance(item, dict) and isinstance(item.get("dst"), str):
                existing_items_by_dst[item["dst"]] = item

    undo_log: list[_UndoEntry] = []
    all_warnings: list[str] = []
    total_changes = 0
    manifest_items: list[dict[str, Any]] = []

    try:
        for idx, action in enumerate(actions, start=1):
            _assert_under_home(action.dst, ctx.home)

            if fail_at is not None and idx == fail_at:
                raise RuntimeError(f"Injected failure at action {idx}")

            changed, desired, warnings, digest = _compute_action_result(action)
            all_warnings.extend(warnings)

            dst_rel = action.dst.relative_to(ctx.home).as_posix()
            dst_existed_before_run = action.dst.exists()
            is_dir = isinstance(action, CopyTree)
            prev_bytes = action.dst.read_bytes() if (not is_dir and action.dst.is_file()) else None
            prev_tree = read_tree_files(action.dst) if (is_dir and action.dst.is_dir()) else None

            created_backup: Path | None = None
            prev_record = existing_items_by_dst.get(dst_rel)
            if prev_record is not None:
                existed_before_first = bool(prev_record.get("existed_before", False))
                backup_rel = prev_record.get("backup_rel")
            else:
                existed_before_first = dst_existed_before_run
                if existed_before_first and changed > 0:
                    backup_rel, created_backup = backup_target_once(
                        action.dst, ctx.home, backups_dir
                    )
                elif existed_before_first:
                    backup_rel, created_backup = backup_target_once(
                        action.dst, ctx.home, backups_dir
                    )
                else:
                    backup_rel = None

            if changed > 0:
                if isinstance(action, CopyTree):
                    assert isinstance(desired, dict)
                    _apply_tree_write(action.dst, desired, action.preserve_dst_names)
                else:
                    assert isinstance(desired, bytes)
                    _apply_bytes_write(action.dst, desired)
                total_changes += changed

            undo_log.append(
                _UndoEntry(
                    dst=action.dst,
                    existed_before_run=dst_existed_before_run,
                    is_dir=is_dir,
                    prev_bytes=prev_bytes,
                    prev_tree=prev_tree,
                    created_backup=created_backup,
                )
            )

            manifest_items.append(
                {
                    "kind": action.kind,
                    "dst": dst_rel,
                    "existed_before": existed_before_first,
                    "backup_rel": backup_rel,
                    "sha256": digest,
                }
            )

        repo_commit = get_repo_commit(ctx.repo_root)
        write_manifest_if_changed(
            manifest_path,
            repo_commit=repo_commit,
            items=manifest_items,
            changes=total_changes,
        )
        return total_changes, all_warnings

    except Exception as exc:
        for entry in reversed(undo_log):
            _restore_undo_entry(entry, ctx.home)
        if not backups_existed and backups_dir.exists():
            shutil.rmtree(backups_dir, ignore_errors=True)
        if not runtime_home_existed and ctx.runtime_home.exists():
            shutil.rmtree(ctx.runtime_home, ignore_errors=True)
        raise ExecutionRollbackError(len(undo_log), all_warnings, exc) from exc


def uninstall_from_manifest(ctx: Context) -> int:
    """Restore pre-install state using manifest.json and remove runtime_home."""
    manifest_path = ctx.runtime_home / "manifest.json"
    if not manifest_path.is_file():
        if ctx.runtime_home.exists():
            shutil.rmtree(ctx.runtime_home)
        return 0

    manifest = load_manifest(manifest_path)
    assert manifest is not None
    backups_dir = ctx.runtime_home / "backups"
    changes = 0

    items = manifest.get("items", [])
    for item in reversed(items):
        if not isinstance(item, dict):
            continue
        dst_rel = item.get("dst")
        if not isinstance(dst_rel, str):
            continue
        dst = ctx.home / dst_rel
        _assert_under_home(dst, ctx.home)
        existed_before = bool(item.get("existed_before", False))
        backup_rel = item.get("backup_rel")

        if not existed_before:
            if dst.is_dir():
                changes += len(read_tree_files(dst))
                shutil.rmtree(dst)
                _cleanup_empty_parents(dst, ctx.home)
            elif dst.is_file():
                changes += 1
                dst.unlink()
                _cleanup_empty_parents(dst, ctx.home)
        elif isinstance(backup_rel, str):
            backup_path = backups_dir / backup_rel
            if backup_path.is_dir():
                if dst.is_dir():
                    shutil.rmtree(dst)
                shutil.copytree(backup_path, dst)
                changes += len(read_tree_files(dst))
            elif backup_path.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_path, dst)
                changes += 1

    if ctx.runtime_home.exists():
        shutil.rmtree(ctx.runtime_home)

    return changes
