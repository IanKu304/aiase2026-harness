"""Core data types (Context and Action) for the aiase-harness installer."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Union

BEGIN_MARKER = "<!-- aiase-harness:begin -->"
END_MARKER = "<!-- aiase-harness:end -->"


@dataclass(frozen=True)
class Context:
    """Execution context passed to adapters and the executor."""

    repo_root: Path
    home: Path
    runtime_home: Path
    local_dir: Path
    packs: tuple[str, ...] = ()


@dataclass(frozen=True)
class CopyFile:
    """Copy a single file from src to dst."""

    src: Path
    dst: Path
    kind: Literal["CopyFile"] = "CopyFile"


@dataclass(frozen=True)
class CopyTree:
    """Copy a directory tree from src to dst (optionally using pre-transformed files)."""

    src: Path
    dst: Path
    expected_files: dict[str, bytes] | None = None
    exclude_names: frozenset[str] = field(
        default_factory=lambda: frozenset({"__pycache__", "last_payload.json"})
    )
    preserve_dst_names: frozenset[str] = field(default_factory=frozenset)
    kind: Literal["CopyTree"] = "CopyTree"


@dataclass(frozen=True)
class MergeJson:
    """Merge a JSON fragment into dst according to owner_key and mode."""

    dst: Path
    fragment: dict[str, Any]
    owner_key: str
    mode: Literal["claude_settings", "replace_groups"] = "claude_settings"
    home: Path | None = None
    kind: Literal["MergeJson"] = "MergeJson"


@dataclass(frozen=True)
class ManagedBlock:
    """Maintain a <!-- aiase-harness:begin --> ... <!-- aiase-harness:end --> block in dst."""

    dst: Path
    text: str
    kind: Literal["ManagedBlock"] = "ManagedBlock"


Action = Union[CopyFile, CopyTree, MergeJson, ManagedBlock]


def substitute_runtime_home(obj: Any, runtime_home_posix: str) -> Any:
    """Recursively replace {{RUNTIME_HOME}} in strings within a JSON-like structure."""
    if isinstance(obj, str):
        return obj.replace("{{RUNTIME_HOME}}", runtime_home_posix)
    if isinstance(obj, list):
        return [substitute_runtime_home(item, runtime_home_posix) for item in obj]
    if isinstance(obj, dict):
        return {k: substitute_runtime_home(v, runtime_home_posix) for k, v in obj.items()}
    return obj


def substitute_runtime_home_in_files(
    expected_files: dict[str, bytes],
    runtime_home_posix: str,
) -> dict[str, bytes]:
    """Replace {{RUNTIME_HOME}} in UTF-8 .md files; keep non-UTF-8 or other files byte-for-byte."""
    result: dict[str, bytes] = {}
    for rel_path, content in expected_files.items():
        if rel_path.endswith(".md"):
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                result[rel_path] = content
            else:
                result[rel_path] = text.replace(
                    "{{RUNTIME_HOME}}", runtime_home_posix
                ).encode("utf-8")
        else:
            result[rel_path] = content
    return result
