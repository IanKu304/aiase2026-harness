"""Action executor, dry-run planner, rollback, and uninstall for aiase-harness."""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness.actions import (
    Action,
    Context,
    CopyFile,
    CopyTree,
    ManagedBlock,
    MergeJson,
    WriteFile,
)
from harness.manifest import (
    atomic_write_bytes,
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

    def __init__(
        self,
        reverted_count: int,
        warnings: list[str],
        cause: BaseException,
        rollback_failures: list[tuple[Path, str]] | None = None,
    ) -> None:
        super().__init__(str(cause))
        self.reverted_count = reverted_count
        self.warnings = warnings
        self.cause = cause
        self.rollback_failures: list[tuple[Path, str]] = rollback_failures or []


def read_tree_files(root: Path, exclude_names: frozenset[str] = frozenset()) -> dict[str, bytes]:
    """Read all regular files under root as {posix_relpath: bytes}, never following symlinks."""
    files: dict[str, bytes] = {}
    if root.is_symlink() or not root.is_dir():
        return files
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        cur_dir = Path(dirpath)
        dirnames[:] = sorted(
            d
            for d in dirnames
            if d not in exclude_names and not (cur_dir / d).is_symlink()
        )
        for fname in sorted(filenames):
            if fname in exclude_names:
                continue
            fpath = cur_dir / fname
            if fpath.is_symlink() or not fpath.is_file():
                continue
            rel_posix = fpath.relative_to(root).as_posix()
            files[rel_posix] = fpath.read_bytes()
    return files


def _assert_under_home(dst: Path, home: Path, *, check_symlinks: bool = True) -> None:
    """Ensure dst resolves strictly inside home (not equal to home) and has no symlink components."""
    dst_res = dst.resolve()
    home_res = home.resolve()
    if dst_res == home_res:
        raise ValueError(f"Refusing to target --home itself: {dst_res}")
    try:
        dst_res.relative_to(home_res)
    except ValueError as exc:
        raise ValueError(f"Refusing path outside --home ({home_res}): {dst_res}") from exc
    if check_symlinks:
        try:
            rel = dst.relative_to(home)
        except ValueError as exc:
            raise ValueError(f"Refusing path not lexically under --home ({home}): {dst}") from exc
        if ".." in rel.parts:
            raise ValueError(f"Refusing '..' in destination path: {dst}")
        cur = home
        for part in rel.parts:
            cur = cur / part
            if cur.is_symlink():
                raise ValueError(f"Refusing symlink in destination path: {cur}")


def _assert_tree_no_symlinks(dst: Path, rel_paths: Iterable[str]) -> None:
    """Ensure no existing path component under dst for rel_paths is a symlink."""
    if dst.is_symlink():
        raise ValueError(f"Refusing symlink in destination path: {dst}")
    for rel_posix in rel_paths:
        cur = dst
        for part in Path(rel_posix).parts:
            cur = cur / part
            if cur.is_symlink():
                raise ValueError(f"Refusing symlink in destination path: {cur}")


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

    if isinstance(action, WriteFile):
        desired = action.content
        existing = action.dst.read_bytes() if action.dst.is_file() else None
        changed = 0 if existing == desired else 1
        return changed, desired, [], sha256_bytes(desired)

    raise TypeError(f"Unsupported action type: {type(action)!r}")


def _apply_bytes_write(dst: Path, data: bytes) -> None:
    atomic_write_bytes(dst, data)


def _apply_tree_write(
    dst: Path,
    desired_tree: dict[str, bytes],
    preserve_dst_names: frozenset[str],
) -> None:
    _assert_tree_no_symlinks(dst, desired_tree.keys())
    dst.mkdir(parents=True, exist_ok=True)
    existing_tree = read_tree_files(dst)
    for rel_posix in sorted(existing_tree.keys(), reverse=True):
        if rel_posix not in desired_tree and rel_posix not in preserve_dst_names:
            stale_path = dst / rel_posix
            if stale_path.is_symlink():
                raise ValueError(f"Refusing symlink in destination path: {stale_path}")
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
            _apply_bytes_write(target, data)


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
            _apply_bytes_write(p, data)
    elif not entry.is_dir and entry.prev_bytes is not None:
        _apply_bytes_write(entry.dst, entry.prev_bytes)

    if entry.created_backup is not None and entry.created_backup.exists():
        if entry.created_backup.is_dir():
            shutil.rmtree(entry.created_backup)
        elif entry.created_backup.is_file():
            entry.created_backup.unlink()
        _cleanup_empty_parents(entry.created_backup, home)


def _validate_manifest_item(
    item: dict[str, Any],
    home: Path,
    backups_dir: Path,
) -> tuple[str, Path, bool, Path | None]:
    """Validate and resolve a manifest item's dst and optional backup_path."""
    dst_rel = item.get("dst")
    if not isinstance(dst_rel, str) or not dst_rel or Path(dst_rel).is_absolute():
        raise ValueError(f"Invalid manifest dst path: {dst_rel!r}")
    dst = home / dst_rel
    _assert_under_home(dst, home)
    existed_before = bool(item.get("existed_before", False))
    backup_rel = item.get("backup_rel")
    backup_path: Path | None = None
    if existed_before and backup_rel is not None:
        if not isinstance(backup_rel, str) or not backup_rel or Path(backup_rel).is_absolute():
            raise ValueError(f"Invalid manifest backup_rel path: {backup_rel!r}")
        backup_path = backups_dir / backup_rel
        _assert_under_home(backup_path, home)
        _assert_under_home(backup_path, backups_dir)
    return dst_rel, dst, existed_before, backup_path


def _restore_or_remove_target(
    dst: Path,
    existed_before: bool,
    backup_path: Path | None,
    home: Path,
) -> int:
    """Restore dst from backup_path if existed_before, otherwise remove dst. Return change count."""
    if not existed_before or backup_path is None:
        if dst.is_dir():
            count = len(read_tree_files(dst))
            shutil.rmtree(dst)
            _cleanup_empty_parents(dst, home)
            return count
        if dst.is_file():
            dst.unlink()
            _cleanup_empty_parents(dst, home)
            return 1
        return 0
    if backup_path.is_dir():
        if dst.is_dir():
            shutil.rmtree(dst)
        shutil.copytree(backup_path, dst)
        return len(read_tree_files(dst))
    if backup_path.is_file():
        _apply_bytes_write(dst, backup_path.read_bytes())
        return 1
    return 0


def plan_changes(actions: list[Action], ctx: Context | None = None) -> tuple[int, list[str]]:
    """Compute total file changes and warnings for dry-run without touching disk."""
    total_changes = 0
    all_warnings: list[str] = []
    for action in actions:
        changed, _, warnings, _ = _compute_action_result(action)
        total_changes += changed
        all_warnings.extend(warnings)
    if ctx is not None:
        manifest = load_manifest(ctx.runtime_home / "manifest.json")
        if manifest is not None:
            planned_dsts = {action.dst.relative_to(ctx.home).as_posix() for action in actions}
            for item in manifest.get("items", []):
                if not isinstance(item, dict):
                    continue
                dst_rel = item.get("dst")
                if not isinstance(dst_rel, str) or dst_rel in planned_dsts:
                    continue
                dst = ctx.home / dst_rel
                if dst.is_dir():
                    total_changes += len(read_tree_files(dst))
                elif dst.is_file():
                    total_changes += 1
    return total_changes, all_warnings


def execute_actions(ctx: Context, actions: list[Action]) -> tuple[int, list[str]]:
    """Execute all planned actions with backup, manifest recording, and rollback on failure."""
    _assert_under_home(ctx.runtime_home, ctx.home)
    for action in actions:
        _assert_under_home(action.dst, ctx.home)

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
            if fail_at is not None and idx == fail_at:
                raise RuntimeError(f"Injected failure at action {idx}")

            changed, desired, warnings, digest = _compute_action_result(action)
            all_warnings.extend(warnings)

            dst_rel = action.dst.relative_to(ctx.home).as_posix()
            dst_existed_before_run = action.dst.exists()
            is_dir = isinstance(action, CopyTree)
            prev_bytes = action.dst.read_bytes() if (not is_dir and action.dst.is_file()) else None
            prev_tree = read_tree_files(action.dst) if (is_dir and action.dst.is_dir()) else None

            if is_dir:
                assert isinstance(desired, dict)
                _assert_tree_no_symlinks(action.dst, desired.keys())

            prev_record = existing_items_by_dst.get(dst_rel)
            pending_backup_path: Path | None = None
            if prev_record is None and dst_existed_before_run:
                candidate_backup = backups_dir / dst_rel
                if not candidate_backup.exists():
                    pending_backup_path = candidate_backup

            undo_entry = _UndoEntry(
                dst=action.dst,
                existed_before_run=dst_existed_before_run,
                is_dir=is_dir,
                prev_bytes=prev_bytes,
                prev_tree=prev_tree,
                created_backup=pending_backup_path,
            )
            undo_log.append(undo_entry)

            if prev_record is not None:
                existed_before_first = bool(prev_record.get("existed_before", False))
                backup_rel = prev_record.get("backup_rel")
            else:
                existed_before_first = dst_existed_before_run
                if existed_before_first:
                    backup_rel, created_backup = backup_target_once(
                        action.dst, ctx.home, backups_dir
                    )
                    undo_entry.created_backup = created_backup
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

            manifest_items.append(
                {
                    "kind": action.kind,
                    "dst": dst_rel,
                    "existed_before": existed_before_first,
                    "backup_rel": backup_rel,
                    "sha256": digest,
                }
            )

        planned_dsts = {action.dst.relative_to(ctx.home).as_posix() for action in actions}
        pruned_backups: list[Path] = []
        if existing_manifest is not None:
            raw_items = existing_manifest.get("items", [])
            if isinstance(raw_items, list):
                for item in reversed(raw_items):
                    if not isinstance(item, dict):
                        continue
                    dst_rel = item.get("dst")
                    if not isinstance(dst_rel, str) or dst_rel in planned_dsts:
                        continue
                    _, dst, existed_before, backup_path = _validate_manifest_item(
                        item, ctx.home, backups_dir
                    )
                    dst_existed = dst.exists()
                    is_dir = dst.is_dir()
                    prev_bytes = dst.read_bytes() if (not is_dir and dst.is_file()) else None
                    prev_tree = read_tree_files(dst) if is_dir else None
                    undo_log.append(
                        _UndoEntry(
                            dst=dst,
                            existed_before_run=dst_existed,
                            is_dir=is_dir,
                            prev_bytes=prev_bytes,
                            prev_tree=prev_tree,
                            created_backup=None,
                        )
                    )
                    total_changes += _restore_or_remove_target(
                        dst, existed_before, backup_path, ctx.home
                    )
                    if backup_path is not None and backup_path.exists():
                        pruned_backups.append(backup_path)

        repo_commit = get_repo_commit(ctx.repo_root)
        write_manifest_if_changed(
            manifest_path,
            repo_commit=repo_commit,
            items=manifest_items,
            changes=total_changes,
        )
        for bpath in pruned_backups:
            if bpath.is_dir():
                shutil.rmtree(bpath)
            elif bpath.is_file():
                bpath.unlink()
            _cleanup_empty_parents(bpath, backups_dir)
        return total_changes, all_warnings

    except (Exception, KeyboardInterrupt) as exc:
        rollback_failures: list[tuple[Path, str]] = []
        for entry in reversed(undo_log):
            try:
                _restore_undo_entry(entry, ctx.home)
            except Exception as rb_exc:
                rollback_failures.append((entry.dst, str(rb_exc)))
        if not backups_existed and backups_dir.exists():
            try:
                shutil.rmtree(backups_dir)
            except OSError as rb_exc:
                rollback_failures.append((backups_dir, str(rb_exc)))
        if not runtime_home_existed and ctx.runtime_home.exists():
            try:
                shutil.rmtree(ctx.runtime_home)
            except OSError as rb_exc:
                rollback_failures.append((ctx.runtime_home, str(rb_exc)))
        raise ExecutionRollbackError(
            len(undo_log),
            all_warnings,
            exc,
            rollback_failures=rollback_failures,
        ) from exc


def uninstall_from_manifest(ctx: Context) -> int:
    """Restore pre-install state using manifest.json and remove runtime_home."""
    _assert_under_home(ctx.runtime_home, ctx.home)
    manifest_path = ctx.runtime_home / "manifest.json"
    if not manifest_path.is_file():
        if ctx.runtime_home.exists():
            shutil.rmtree(ctx.runtime_home)
        return 0

    manifest = load_manifest(manifest_path)
    assert manifest is not None
    backups_dir = ctx.runtime_home / "backups"
    items = manifest.get("items", [])
    if not isinstance(items, list):
        raise ValueError("Invalid manifest items list")

    validated_items: list[tuple[Path, bool, Path | None]] = []
    for item in reversed(items):
        if not isinstance(item, dict):
            continue
        _, dst, existed_before, backup_path = _validate_manifest_item(
            item, ctx.home, backups_dir
        )
        validated_items.append((dst, existed_before, backup_path))

    changes = 0
    for dst, existed_before, backup_path in validated_items:
        changes += _restore_or_remove_target(dst, existed_before, backup_path, ctx.home)

    if ctx.runtime_home.exists():
        shutil.rmtree(ctx.runtime_home)

    return changes
