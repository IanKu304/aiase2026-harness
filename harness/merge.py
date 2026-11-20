"""JSON merging and managed-block helpers for the aiase-harness installer."""

from __future__ import annotations

import copy
import os
import re
from pathlib import Path
from typing import Any

from harness.actions import BEGIN_MARKER, END_MARKER

HARNESS_GUARD_FILENAMES: tuple[str, ...] = (
    "realdata_guard.py",
    "readonly_guard.py",
    "claude_hook_agy_gate.py",
)


def _normalize_for_match(text: str, home: Path | None = None) -> str:
    """Normalize backslashes, expand leading ~ and $HOME to home's posix path, and fold case on Windows."""
    s = text.replace("\\", "/")
    if home is not None:
        home_posix = home.as_posix().rstrip("/")
        s = re.sub(r'(^|[\s"\'(])~(?=/|$)', lambda m: f"{m.group(1)}{home_posix}", s)
        s = re.sub(
            r'(^|[\s"\'(=])(?:\$\{HOME\}|\$HOME)(?=/|$)',
            lambda m: f"{m.group(1)}{home_posix}",
            s,
        )
    if os.name == "nt":
        s = s.lower()
    return s


def _is_managed_or_legacy_command(cmd: str, home: Path | None = None) -> bool:
    """Return True if a hook command belongs to current or legacy aiase-harness."""
    norm_cmd = _normalize_for_match(cmd, home)
    a02_marker = "a02_aiase-harness" if os.name == "nt" else "A02_aiase-harness"

    if ".aiase-harness" in norm_cmd or a02_marker in norm_cmd:
        return True

    if home is not None:
        norm_home = _normalize_for_match(home.as_posix().rstrip("/"), home)
        legacy_prefixes = (
            f"{norm_home}/.claude/hooks/",
            f"{norm_home}/.gemini/config/hooks/",
        )
    else:
        legacy_prefixes = (
            "~/.claude/hooks/",
            "~/.gemini/config/hooks/",
        )

    if any(prefix in norm_cmd for prefix in legacy_prefixes):
        return any(
            re.search(rf"/{re.escape(guard)}(?:$|[\s\"'])", norm_cmd)
            for guard in HARNESS_GUARD_FILENAMES
        )
    return False


def _is_managed_or_legacy_hook(hook: Any, home: Path | None = None) -> bool:
    """Return True if a single hook dict belongs to aiase-harness (current or legacy)."""
    if not isinstance(hook, dict):
        return False
    cmd = hook.get("command")
    return isinstance(cmd, str) and _is_managed_or_legacy_command(cmd, home)


def _is_managed_or_legacy_hook_entry(entry: Any, home: Path | None = None) -> bool:
    """Return True if all hooks in an entry belong to aiase-harness (current or legacy)."""
    if not isinstance(entry, dict):
        return False
    hooks = entry.get("hooks")
    if not isinstance(hooks, list) or not hooks:
        return False
    return all(_is_managed_or_legacy_hook(hook, home) for hook in hooks)


def _merge_string_list(
    existing: list[Any],
    incoming: list[Any],
    *,
    drop_legacy_a02: bool = False,
    home: Path | None = None,
) -> list[Any]:
    """Merge string lists, optionally dropping legacy A02 entries and deduplicating."""
    a02_marker = "a02_aiase-harness" if os.name == "nt" else "A02_aiase-harness"
    result: list[Any] = []
    for item in existing:
        if isinstance(item, str):
            norm_item = _normalize_for_match(item, home)
            if drop_legacy_a02 and a02_marker in norm_item:
                continue
            if ".aiase-harness" in norm_item and item not in incoming:
                continue
        if item not in result:
            result.append(item)
    for item in incoming:
        if item not in result:
            result.append(item)
    return result


def merge_claude_settings(
    existing: dict[str, Any],
    fragment: dict[str, Any],
    *,
    home: Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Merge Claude settings.fragment.json into existing settings.json."""
    merged: dict[str, Any] = copy.deepcopy(existing)
    warnings: list[str] = []

    # Permissions
    frag_perms = fragment.get("permissions")
    if isinstance(frag_perms, dict):
        dst_perms = merged.setdefault("permissions", {})
        if not isinstance(dst_perms, dict):
            dst_perms = {}
            merged["permissions"] = dst_perms

        if isinstance(frag_perms.get("allow"), list):
            cur_allow = dst_perms.get("allow", [])
            if not isinstance(cur_allow, list):
                cur_allow = []
            dst_perms["allow"] = _merge_string_list(
                cur_allow, frag_perms["allow"], drop_legacy_a02=True, home=home
            )

        if isinstance(frag_perms.get("deny"), list):
            cur_deny = dst_perms.get("deny", [])
            if not isinstance(cur_deny, list):
                cur_deny = []
            dst_perms["deny"] = _merge_string_list(
                cur_deny, frag_perms["deny"], home=home
            )

    # Hooks
    frag_hooks = fragment.get("hooks")
    if isinstance(frag_hooks, dict):
        dst_hooks = merged.setdefault("hooks", {})
        if not isinstance(dst_hooks, dict):
            dst_hooks = {}
            merged["hooks"] = dst_hooks

        for event_name, frag_entries in frag_hooks.items():
            if not isinstance(frag_entries, list):
                continue
            cur_entries = dst_hooks.get(event_name, [])
            if not isinstance(cur_entries, list):
                cur_entries = []
            kept: list[Any] = []
            for e in cur_entries:
                if not isinstance(e, dict) or not isinstance(e.get("hooks"), list):
                    kept.append(e)
                    continue
                hooks_list = e["hooks"]
                remaining = [h for h in hooks_list if not _is_managed_or_legacy_hook(h, home)]
                if len(remaining) == len(hooks_list):
                    kept.append(e)
                elif remaining:
                    updated_entry = copy.deepcopy(e)
                    updated_entry["hooks"] = remaining
                    kept.append(updated_entry)
            for entry in frag_entries:
                copied = copy.deepcopy(entry)
                if copied not in kept:
                    kept.append(copied)
            dst_hooks[event_name] = kept

    # Env
    frag_env = fragment.get("env")
    if isinstance(frag_env, dict):
        dst_env = merged.setdefault("env", {})
        if not isinstance(dst_env, dict):
            dst_env = {}
            merged["env"] = dst_env

        for key, value in frag_env.items():
            if key in dst_env and dst_env[key] != value:
                warnings.append(f"[WARN] env {key} kept existing value")
            else:
                dst_env[key] = copy.deepcopy(value)

    return merged, warnings


def merge_replace_groups(
    existing: dict[str, Any],
    fragment: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Replace top-level hook groups present in fragment while preserving others."""
    merged: dict[str, Any] = copy.deepcopy(existing)
    for group_name, group_value in fragment.items():
        merged[group_name] = copy.deepcopy(group_value)
    return merged, []


def apply_managed_block(existing_bytes: bytes | None, block_text: str) -> bytes:
    """Insert or update the aiase-harness managed block without altering outside bytes."""
    norm_text = block_text.replace("\r\n", "\n").replace("\r", "\n").strip()
    block_bytes = f"{BEGIN_MARKER}\n{norm_text}\n{END_MARKER}\n".encode("utf-8")

    if not existing_bytes:
        return block_bytes

    begin_b = BEGIN_MARKER.encode("utf-8")
    end_b = END_MARKER.encode("utf-8")

    if begin_b in existing_bytes and end_b in existing_bytes:
        begin_idx = existing_bytes.index(begin_b)
        end_pos = existing_bytes.index(end_b, begin_idx) + len(end_b)
        if existing_bytes[end_pos : end_pos + 2] == b"\r\n":
            end_pos += 2
        elif existing_bytes[end_pos : end_pos + 1] == b"\n":
            end_pos += 1
        return existing_bytes[:begin_idx] + block_bytes + existing_bytes[end_pos:]

    # Legacy: the file already holds exactly these rules without markers
    # (a pre-harness hand copy). Adopt it instead of appending a duplicate.
    # Uninstall still restores the original bytes from backup.
    legacy_text = existing_bytes.decode("utf-8", errors="replace").lstrip("﻿")
    if legacy_text.replace("\r\n", "\n").replace("\r", "\n").strip() == norm_text:
        return block_bytes

    if existing_bytes.endswith(b"\n"):
        return existing_bytes + block_bytes
    return existing_bytes + b"\n" + block_bytes
