#!/usr/bin/env python3
"""
agy_guard.py - Protected path guard for delegating tasks.
Ensures tests/ and specs remain strictly read-only for delegates.
Conforms to docs/exec-plans/guard_and_sync_contract.md.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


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


def take_snapshot(root: Path, protect_list: list[str]) -> dict[str, bytes]:
    """Snapshots all files under protected paths relative to root."""
    snapshot: dict[str, bytes] = {}
    for rel in protect_list:
        target = root / rel
        if target.is_symlink() or not target.exists():
            continue
        if target.is_file():
            rel_posix = target.relative_to(root).as_posix()
            snapshot[rel_posix] = target.read_bytes()
        elif target.is_dir():
            for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
                dirnames[:] = [
                    d
                    for d in dirnames
                    if d not in ("__pycache__", ".pytest_cache")
                    and not (Path(dirpath) / d).is_symlink()
                ]
                for f in filenames:
                    fp = Path(dirpath) / f
                    if fp.is_symlink() or not fp.is_file():
                        continue
                    rel_posix = fp.relative_to(root).as_posix()
                    snapshot[rel_posix] = fp.read_bytes()
    return snapshot


def scan_current(root: Path, protect_list: list[str]) -> dict[str, bytes]:
    """Scans all current files under protected paths relative to root."""
    current: dict[str, bytes] = {}
    for rel in protect_list:
        target = root / rel
        if target.is_symlink():
            rel_posix = target.relative_to(root).as_posix()
            current[rel_posix] = b"\x00__SYMLINK__\xff"
            continue
        if not target.exists():
            continue
        if target.is_file():
            rel_posix = target.relative_to(root).as_posix()
            current[rel_posix] = target.read_bytes()
        elif target.is_dir():
            for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
                for d in dirnames:
                    dp = Path(dirpath) / d
                    if dp.is_symlink():
                        rel_posix = dp.relative_to(root).as_posix()
                        current[rel_posix] = b"\x00__SYMLINK__\xff"
                dirnames[:] = [
                    d
                    for d in dirnames
                    if d not in ("__pycache__", ".pytest_cache")
                    and not (Path(dirpath) / d).is_symlink()
                ]
                for f in filenames:
                    fp = Path(dirpath) / f
                    if "__pycache__" in fp.parts or ".pytest_cache" in fp.parts:
                        continue
                    rel_posix = fp.relative_to(root).as_posix()
                    if fp.is_symlink():
                        current[rel_posix] = b"\x00__SYMLINK__\xff"
                    elif fp.is_file():
                        current[rel_posix] = fp.read_bytes()
    return current


def restore_paths(
    root: Path,
    snapshot: dict[str, bytes],
    modified: set[str],
    deleted: set[str],
    added: set[str],
) -> None:
    """Restores modified and deleted files from snapshot, and removes added files."""
    for rel_posix in modified | deleted:
        dest = root / rel_posix
        if dest.is_symlink():
            try:
                dest.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            dest.resolve().relative_to(root)
        except ValueError:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(snapshot[rel_posix])

    for rel_posix in added:
        dest = root / rel_posix
        if dest.is_symlink():
            try:
                dest.unlink(missing_ok=True)
            except OSError:
                try:
                    dest.rmdir()
                except OSError:
                    pass
        elif dest.is_file():
            dest.unlink(missing_ok=True)
        elif dest.is_dir():
            shutil.rmtree(dest, ignore_errors=True)

        parent = dest.parent
        while parent != root:
            try:
                parent.rmdir()
            except OSError:
                break
            parent = parent.parent


def main(argv: list[str] | None = None) -> int:
    _reconfigure_io()

    if argv is None:
        argv = sys.argv[1:]

    if "--" not in argv:
        return 2

    sep_idx = argv.index("--")
    guard_tokens = argv[:sep_idx]
    cmd_tokens = argv[sep_idx + 1 :]

    if not cmd_tokens:
        return 2

    parser = argparse.ArgumentParser(description="Protected path guard")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--protect", action="append", default=None)

    args = parser.parse_args(guard_tokens)
    root = args.root.resolve()
    protect_list = (
        args.protect
        if args.protect is not None
        else ["tests", "docs/product-specs"]
    )

    for rel in protect_list:
        p = Path(rel)
        resolved_p = p.resolve() if p.is_absolute() else (root / p).resolve()
        try:
            resolved_p.relative_to(root)
        except ValueError:
            print(f"[GUARD-ERROR] protected path outside root: {rel}")
            sys.stdout.flush()
            return 2

    cmd_name = cmd_tokens[0]
    resolved_exe = shutil.which(cmd_name)
    if resolved_exe is None:
        print(f"[GUARD-ERROR] command not found: {cmd_name}")
        sys.stdout.flush()
        return 127

    cmd_to_run = [resolved_exe, *cmd_tokens[1:]]

    snapshot = take_snapshot(root, protect_list)

    exit_code = 0
    interrupted = False
    cmd_exc: BaseException | None = None
    all_violations: list[str] = []

    try:
        proc = subprocess.run(cmd_to_run, cwd=str(root))
        exit_code = proc.returncode
    except KeyboardInterrupt as exc:
        interrupted = True
        cmd_exc = exc
    except BaseException as exc:
        cmd_exc = exc
    finally:
        current = scan_current(root, protect_list)

        modified: set[str] = set()
        deleted: set[str] = set()
        added: set[str] = set()

        for path_str, orig_bytes in snapshot.items():
            if path_str not in current:
                deleted.add(path_str)
            elif current[path_str] != orig_bytes:
                modified.add(path_str)

        for path_str in current:
            if path_str not in snapshot:
                added.add(path_str)

        all_violations = sorted(modified | deleted | added)

        if all_violations:
            restore_paths(root, snapshot, modified, deleted, added)
            for path_str in all_violations:
                print(f"[GUARD-FAIL] protected path changed: {path_str} (restored)")
            sys.stdout.flush()

    if all_violations:
        return 3

    if interrupted:
        return 130
    if cmd_exc is not None:
        raise cmd_exc

    print("[GUARD-PASS]")
    sys.stdout.flush()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
