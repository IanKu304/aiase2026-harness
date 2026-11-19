"""JSON merging and managed-block helpers for the aiase-harness installer."""

from __future__ import annotations

import copy
from typing import Any

from harness.actions import BEGIN_MARKER, END_MARKER

LEGACY_HOOK_MARKERS: tuple[str, ...] = (
    ".aiase-harness",
    "A02_aiase-harness",
    "~/.claude/hooks/realdata_guard.py",
    "~/.gemini/config/hooks/",
)


def _is_managed_or_legacy_hook_entry(entry: Any) -> bool:
    """Return True if a PreToolUse hook entry belongs to aiase-harness (current or legacy)."""
    if not isinstance(entry, dict):
        return False
    hooks = entry.get("hooks")
    if not isinstance(hooks, list):
        return False
    for hook in hooks:
        if not isinstance(hook, dict):
            continue
        cmd = hook.get("command")
        if isinstance(cmd, str) and any(marker in cmd for marker in LEGACY_HOOK_MARKERS):
            return True
    return False


def _merge_string_list(
    existing: list[Any],
    incoming: list[Any],
    *,
    drop_legacy_a02: bool = False,
) -> list[Any]:
    """Merge string lists, optionally dropping legacy A02 entries and deduplicating."""
    result: list[Any] = []
    for item in existing:
        if drop_legacy_a02 and isinstance(item, str) and "A02_aiase-harness" in item:
            continue
        if isinstance(item, str) and ".aiase-harness" in item and item not in incoming:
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
                cur_allow, frag_perms["allow"], drop_legacy_a02=True
            )

        if isinstance(frag_perms.get("deny"), list):
            cur_deny = dst_perms.get("deny", [])
            if not isinstance(cur_deny, list):
                cur_deny = []
            dst_perms["deny"] = _merge_string_list(cur_deny, frag_perms["deny"])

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
            kept = [e for e in cur_entries if not _is_managed_or_legacy_hook_entry(e)]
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

    if existing_bytes.endswith(b"\n"):
        return existing_bytes + block_bytes
    return existing_bytes + b"\n" + block_bytes
