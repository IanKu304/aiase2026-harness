"""Deterministic manifest and backup management for aiase-harness."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def atomic_write_bytes(dst: Path, data: bytes) -> None:
    """Write data to a temporary file in dst.parent, then atomically os.replace to dst."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dst.name}.",
        suffix=".tmp",
        dir=str(dst.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, dst)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def sha256_bytes(data: bytes) -> str:
    """Return hex SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_tree(files: dict[str, bytes]) -> str:
    """Return a deterministic SHA-256 digest for a mapping of posix_relpath -> bytes."""
    h = hashlib.sha256()
    for rel_posix in sorted(files.keys()):
        h.update(rel_posix.encode("utf-8"))
        h.update(b"\x00")
        h.update(sha256_bytes(files[rel_posix]).encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def get_repo_commit(repo_root: Path) -> str:
    """Return current git HEAD commit hash, or 'unknown' if unavailable."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode == 0:
            commit = proc.stdout.strip()
            if commit:
                return commit
    except OSError:
        pass
    return "unknown"


def load_manifest(manifest_path: Path) -> dict[str, Any] | None:
    """Load manifest.json if it exists."""
    if not manifest_path.is_file():
        return None
    raw = manifest_path.read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid manifest format in {manifest_path}")
    return data


def render_manifest_bytes(
    *,
    repo_commit: str,
    items: list[dict[str, Any]],
) -> bytes:
    """Render deterministic sorted-key JSON bytes with LF line endings."""
    sorted_items = sorted(items, key=lambda item: str(item.get("dst", "")))
    payload: dict[str, Any] = {
        "version": 1,
        "repo_commit": repo_commit,
        "items": sorted_items,
    }
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return text.replace("\r\n", "\n").encode("utf-8")


def write_manifest_if_changed(
    manifest_path: Path,
    *,
    repo_commit: str,
    items: list[dict[str, Any]],
    changes: int,
) -> bool:
    """Write manifest.json only if content changed or changes > 0. Returns True if written."""
    new_bytes = render_manifest_bytes(repo_commit=repo_commit, items=items)
    if changes == 0 and manifest_path.is_file():
        if manifest_path.read_bytes() == new_bytes:
            return False
    if manifest_path.is_file() and manifest_path.read_bytes() == new_bytes:
        return False
    atomic_write_bytes(manifest_path, new_bytes)
    return True


def backup_target_once(
    dst: Path,
    home: Path,
    backups_dir: Path,
) -> tuple[str | None, Path | None]:
    """Back up dst to backups/<rel_posix> only if no backup exists yet.

    Returns (backup_rel_posix, newly_created_backup_path).
    """
    rel_posix = dst.relative_to(home).as_posix()
    backup_path = backups_dir / rel_posix
    if backup_path.exists():
        return rel_posix, None

    backup_path.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_dir():
        shutil.copytree(dst, backup_path)
    elif dst.is_file():
        shutil.copy2(dst, backup_path)
    else:
        return None, None
    return rel_posix, backup_path
