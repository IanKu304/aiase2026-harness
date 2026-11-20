#!/usr/bin/env python3
"""
claude_hook_agy_gate.py - Claude Code PreToolUse(Bash) hook.
Blocks unguarded headless agy executions.
Conforms to docs/exec-plans/guard_and_sync_contract.md.
"""

from __future__ import annotations

import json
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


class Token:
    __slots__ = ("val", "raw", "start", "end")

    def __init__(self, val: str, raw: str, start: int, end: int) -> None:
        self.val = val
        self.raw = raw
        self.start = start
        self.end = end


def split_segments_quote_aware(command: str) -> list[str]:
    """Splits command into segments by ;, newline, |, (, ), and & (unless redirection)."""
    segments: list[str] = []
    current: list[str] = []
    in_quote: str | None = None
    i = 0
    n = len(command)

    while i < n:
        ch = command[i]

        if in_quote is not None:
            if ch == "\\" and in_quote == '"':
                current.append(ch)
                if i + 1 < n:
                    current.append(command[i + 1])
                    i += 2
                    continue
            elif ch == in_quote:
                in_quote = None
                current.append(ch)
                i += 1
                continue
            current.append(ch)
            i += 1
            continue

        if ch in ("'", '"'):
            in_quote = ch
            current.append(ch)
            i += 1
            continue

        if ch == "\\":
            current.append(ch)
            if i + 1 < n:
                current.append(command[i + 1])
                i += 2
                continue
            i += 1
            continue

        if ch in ("\n", "\r", ";", "(", ")"):
            seg = "".join(current).strip()
            if seg:
                segments.append(seg)
            current = []
            i += 1
            continue

        if ch == "|":
            seg = "".join(current).strip()
            if seg:
                segments.append(seg)
            current = []
            if i + 1 < n and command[i + 1] == "|":
                i += 2
            else:
                i += 1
            continue

        if ch == "&":
            prev_non_ws = ""
            for k in range(len(current) - 1, -1, -1):
                if not current[k].isspace():
                    prev_non_ws = current[k]
                    break
            next_char = command[i + 1] if i + 1 < n else ""

            if prev_non_ws in (">", "<") or next_char == ">":
                current.append(ch)
                i += 1
                continue
            else:
                seg = "".join(current).strip()
                if seg:
                    segments.append(seg)
                current = []
                if next_char == "&":
                    i += 2
                else:
                    i += 1
                continue

        current.append(ch)
        i += 1

    seg = "".join(current).strip()
    if seg:
        segments.append(seg)

    return segments


def tokenize_segment(segment: str) -> list[Token]:
    """Tokenizes a segment into unquoted value tokens with start/end positions."""
    tokens: list[Token] = []
    i = 0
    n = len(segment)

    while i < n:
        while i < n and segment[i].isspace():
            i += 1
        if i >= n:
            break

        start = i
        val_parts: list[str] = []
        raw_parts: list[str] = []

        while i < n and not segment[i].isspace():
            ch = segment[i]
            if ch == "'":
                raw_parts.append(ch)
                i += 1
                while i < n and segment[i] != "'":
                    val_parts.append(segment[i])
                    raw_parts.append(segment[i])
                    i += 1
                if i < n and segment[i] == "'":
                    raw_parts.append(segment[i])
                    i += 1
            elif ch == '"':
                raw_parts.append(ch)
                i += 1
                while i < n and segment[i] != '"':
                    if (
                        segment[i] == "\\"
                        and i + 1 < n
                        and segment[i + 1] in ('"', "\\")
                    ):
                        val_parts.append(segment[i + 1])
                        raw_parts.append(segment[i])
                        raw_parts.append(segment[i + 1])
                        i += 2
                    else:
                        val_parts.append(segment[i])
                        raw_parts.append(segment[i])
                        i += 1
                if i < n and segment[i] == '"':
                    raw_parts.append(segment[i])
                    i += 1
            elif ch == "\\":
                raw_parts.append(ch)
                if i + 1 < n:
                    val_parts.append(segment[i + 1])
                    raw_parts.append(segment[i + 1])
                    i += 2
                else:
                    i += 1
            else:
                val_parts.append(ch)
                raw_parts.append(ch)
                i += 1

        tokens.append(Token("".join(val_parts), "".join(raw_parts), start, i))

    return tokens


def _is_env_var(s: str) -> bool:
    if "=" not in s or s.startswith("-"):
        return False
    var_name = s.split("=", 1)[0]
    return var_name.isidentifier()


def _is_agy_cmd(cmd: str) -> bool:
    name = cmd.replace("\\", "/").split("/")[-1].lower()
    return name in ("agy", "agy.exe")


def _has_print_flag(args: list[Token]) -> bool:
    for t in args:
        v = t.val
        if v in ("-p", "--print") or v.startswith(("-p=", "--print=")):
            return True
        if v.startswith("-") and not v.startswith("--") and "p" in v:
            return True
    return False


def _has_mode_plan(args: list[Token]) -> bool:
    for j, t in enumerate(args):
        v = t.val
        if v == "--mode" and j + 1 < len(args) and args[j + 1].val == "plan":
            return True
        if v == "--mode=plan":
            return True
    return False


SHELL_WRAPPERS = {
    "bash",
    "bash.exe",
    "sh",
    "sh.exe",
    "zsh",
    "zsh.exe",
    "powershell",
    "powershell.exe",
    "pwsh",
    "pwsh.exe",
}


def is_unguarded_segment(seg: str) -> bool:
    tokens = tokenize_segment(seg)
    if not tokens:
        return False

    guard_pos = seg.find("agy_guard.py")

    cmd_idx = 0
    while cmd_idx < len(tokens) and _is_env_var(tokens[cmd_idx].val):
        cmd_idx += 1

    if cmd_idx >= len(tokens):
        return False

    cmd_tok = tokens[cmd_idx]
    cmd_base = cmd_tok.val.replace("\\", "/").split("/")[-1].lower()

    if cmd_base in SHELL_WRAPPERS:
        if guard_pos != -1 and guard_pos < cmd_tok.start:
            return False

        arg_cmd: str | None = None
        is_ps = "powershell" in cmd_base or "pwsh" in cmd_base
        for k in range(cmd_idx + 1, len(tokens)):
            t_val = tokens[k].val
            t_low = t_val.lower()
            if is_ps:
                if t_low in ("-c", "-command") and k + 1 < len(tokens):
                    arg_cmd = tokens[k + 1].val
                    break
                elif t_low.startswith("-command:"):
                    arg_cmd = t_val.split(":", 1)[1]
                    break
            else:
                if (
                    t_val == "-c"
                    or (
                        t_val.startswith("-")
                        and not t_val.startswith("--")
                        and "c" in t_val
                    )
                ) and k + 1 < len(tokens):
                    arg_cmd = tokens[k + 1].val
                    break

        if arg_cmd is not None:
            return is_unguarded_agy(arg_cmd)
        return False

    agy_start = -1
    args: list[Token] = []

    if _is_agy_cmd(cmd_tok.val):
        agy_start = cmd_tok.start
        args = tokens[cmd_idx + 1 :]
    else:
        for k in range(cmd_idx + 1, len(tokens)):
            if tokens[k - 1].val == "--" and _is_agy_cmd(tokens[k].val):
                agy_start = tokens[k].start
                args = tokens[k + 1 :]
                break

    if agy_start == -1:
        return False

    if guard_pos != -1 and guard_pos < agy_start:
        return False

    if not _has_print_flag(args):
        return False

    if _has_mode_plan(args):
        return False

    return True


def is_unguarded_agy(command: str) -> bool:
    """Checks whether the command contains an unguarded headless agy call."""
    segments = split_segments_quote_aware(command)
    for seg in segments:
        if is_unguarded_segment(seg):
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    _reconfigure_io()

    try:
        raw = sys.stdin.read()
    except (OSError, UnicodeDecodeError):
        return 0

    if not raw.strip():
        return 0

    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return 0

    if not isinstance(data, dict):
        return 0

    if data.get("tool_name") != "Bash":
        return 0

    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0

    command = tool_input.get("command")
    if not isinstance(command, str):
        return 0

    if is_unguarded_agy(command):
        print(
            "[HOOK-BLOCK] Direct headless agy invocation blocked without agy_guard.py.\n"
            "To safely delegate work without risking protected paths (tests/, specs),\n"
            "wrap your agy call with agy_guard.py:\n\n"
            f'  python "{(Path(__file__).resolve().parent.parent / "scripts" / "agy_guard.py").as_posix()}" -- agy -p <prompt> ...\n'
            "(Read-only reviewers with --mode plan are allowed unwrapped.)\n",
            file=sys.stderr,
        )
        sys.stderr.flush()
        return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
