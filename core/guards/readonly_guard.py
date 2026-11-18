"""agy PreToolUse hook: auto-allow single read-only commands, deny risky ones.

stdin : {"toolCall": {"name": "run_command", "args": {"CommandLine": "..."}}, ...}
stdout: {"decision": "allow" | "deny" | "ask", "reason": "..."}

"ask" hands the call back to agy's normal permission flow (settings.json
allow-list, turbo mode, or the headless auto-deny), so this hook only ever
widens access for the commands listed in ALLOW_* below.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
LAST_PAYLOAD = os.path.join(_HERE, "last_payload.json")
SENSITIVE_FILE = os.environ.get("READONLY_GUARD_SENSITIVE", os.path.join(_HERE, "sensitive_workspaces.json"))

# Any of these means chaining, redirection, or sub-expressions: never auto-allow.
META = re.compile(r"[;&|<>`\r\n]|\$\(|\$\{|@\(")

LIST_CMDS = {"get-childitem", "gci", "ls", "dir", "get-location", "pwd"}
GIT_READ = {"status", "diff", "log"}
GIT_BAD_FLAGS = ("--output", "--ext-diff", "--exec", "--upload-pack", "--receive-pack")

# Denied outright (first word, lower-case).
DENY_CMDS = {
    # print file contents into the model context
    "get-content", "gc", "cat", "type", "select-string", "sls", "more", "findstr",
    # delete / move / overwrite
    "remove-item", "rm", "del", "erase", "rd", "rmdir", "ri",
    "move-item", "mv", "move", "copy-item", "cp", "copy",
    "set-content", "add-content", "out-file", "new-item", "ni",
    # network / install / code execution
    "invoke-webrequest", "iwr", "invoke-restmethod", "irm", "curl", "wget",
    "invoke-expression", "iex", "start-process", "saps",
    "pip", "pip3", "conda", "npm", "npx", "winget", "choco",
    "format-volume", "diskpart",
}
GIT_DENY = {"push", "commit", "checkout", "switch", "reset", "clean", "rebase",
            "merge", "restore", "rm", "mv", "stash", "branch", "tag", "remote",
            "config", "filter-branch", "gc", "prune", "worktree", "submodule", "pull", "fetch", "clone"}


def decide(command: str) -> tuple[str, str]:
    cmd = command.strip()
    if not cmd:
        return "ask", "empty command"
    if META.search(cmd):
        return "ask", "chained/redirected command: not auto-allowed"
    try:
        parts = shlex.split(cmd, posix=False)
    except ValueError:
        return "ask", "unparseable command"
    if not parts:
        return "ask", "empty command"
    head = parts[0].strip("'\"").lower()
    if head.endswith(".exe"):
        head = head[:-4]

    if head in DENY_CMDS:
        return "deny", f"readonly-guard: '{head}' is blocked for agents"
    if head in LIST_CMDS:
        return "allow", f"readonly-guard: listing command '{head}'"
    if head == "git":
        if len(parts) < 2:
            return "ask", "bare git"
        sub = parts[1].lower()
        if sub.startswith("-"):  # git -c ..., git --git-dir ... can run arbitrary code
            return "deny", "readonly-guard: git global options are blocked"
        if sub in GIT_DENY:
            return "deny", f"readonly-guard: 'git {sub}' is blocked for agents"
        if sub in GIT_READ:
            if any(p.lower().startswith(GIT_BAD_FLAGS) for p in parts[2:]):
                return "deny", "readonly-guard: git option that writes or executes"
            return "allow", f"readonly-guard: read-only 'git {sub}'"
    return "ask", "not covered by readonly-guard"


def _norm(p: str) -> str:
    return os.path.normcase(os.path.normpath(p.replace("/", os.sep))).rstrip("\\/")


def load_sensitive(path: str = SENSITIVE_FILE) -> list[str]:
    """Workspaces that hold real data. Missing/broken file -> empty list."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    items = data.get("sensitive_workspaces", []) if isinstance(data, dict) else []
    return [str(x) for x in items if isinstance(x, str) and x.strip()]


def sensitive_workspace(workspaces: list, sensitive: list[str] | None = None) -> str | None:
    roots = load_sensitive() if sensitive is None else sensitive
    for ws in workspaces:
        if not isinstance(ws, str):
            continue
        w = _norm(ws)
        for root in roots:
            r = _norm(root)
            if w == r or w.startswith(r + os.sep):
                return root
    return None


def main() -> int:
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        with open(LAST_PAYLOAD, "w", encoding="utf-8") as fh:  # debugging aid, last call only
            fh.write(raw)
    except OSError:
        pass
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except ValueError:
        payload = {}
    call = payload.get("toolCall") or {}
    args = call.get("args") or {}
    if call.get("name") != "run_command" or not isinstance(args.get("CommandLine"), str):
        decision, reason = "ask", "not a run_command call"
    else:
        decision, reason = decide(args["CommandLine"])
        hit = sensitive_workspace(payload.get("workspacePaths") or [])
        if hit and decision == "ask":
            # Real-data project: never let the agent decide; only read-only commands run.
            decision, reason = "deny", f"readonly-guard: '{hit}' holds real data; agents may not run commands here"
    # Note (agy 1.5.3, verified 2026-11-10): in headless -p mode only "deny" takes
    # effect; "allow" (with or without permissionOverrides) is still soft-denied.
    # The deny list is what protects headless runs, especially under turbo mode.
    sys.stdout.write(json.dumps({"decision": decision, "reason": reason}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
