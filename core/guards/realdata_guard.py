"""PreToolUse 護欄：工具呼叫的路徑或指令提到 REALDATA 資料夾就拒絕。

Claude Code 與 agy 共用同一支，依 stdin 的 JSON 格式自動分辨：
  Claude: {"tool_name": ..., "tool_input": {...}, "cwd": ...}
  agy   : {"toolCall": {"name": ..., "args": {...}}, "cwd": ..., "workspacePaths": [...]}

只檢查「路徑或指令」性質的欄位，不檢查檔案內容，所以文件裡提到這個字不會被擋。
擋的是誤觸；把路徑拆開再拼起來的蓄意繞過不在防護範圍內。
任何例外一律拒絕（寧可誤擋）。
"""
import json
import os
import re
import sys

# REALDATA 作為獨立的一段：前後不是檔名字元。也擋 8.3 短檔名 REALDA~1。
WORD = re.compile(r"(?i)(?<![A-Za-z0-9_.\-])REALDA(?:TA|~\d)(?![A-Za-z0-9_.\-])")
PATH_KEY = re.compile(r"(?i)path|file|dir|cwd|command|cmd|glob|script|code|url|uri|target|includes")
TEXT_KEY = re.compile(r"(?i)content|summary|description|instruction|explanation")
REASON = ("REALDATA 內是列級真實資料，代理不得讀取、列出、搜尋或寫入；在含 REALDATA 的專案內也不得用指令遞迴列出或搜尋"
          "（agy 在這種專案內不得執行任何指令）。請改用搜尋工具並限定在程式子資料夾內。"
          "需要真實資料的步驟請交給使用者在 REALDATA 的啟動檔視窗執行，只回報數量。")


def hit(value, checked):
    """value 之下，屬於路徑或指令欄位的字串是否提到 REALDATA。"""
    if isinstance(value, str):
        return checked and bool(WORD.search(value))
    if isinstance(value, dict):
        return any(hit(v, (checked or bool(PATH_KEY.search(k))) and not TEXT_KEY.search(k))
                   for k, v in value.items())
    if isinstance(value, list):
        return any(hit(v, checked) for v in value)
    return False


REAL = "REAL" + "DATA"
# 會往下走訪整棵資料夾的指令：遞迴列出、搜尋、複製、打包
RECURSIVE = re.compile(
    r"(?i)(?:^|[\s;|&(])(?:ls|dir|gci|get-childitem|cp|copy|copy-item|xcopy|robocopy|grep|select-string|sls|du|tar|zip|7z)"
    r"\b[^|;&]*\s(?:-[a-z]*r[a-z]*\b|/s\b)"
    r"|(?:^|[\s;|&(])(?:find|tree|fd|rg|compress-archive)\b|\*\*|\bos\.walk\b|\brglob\b")
SEARCH_TOOL = re.compile(r"(?i)find|grep|search")


def strings(value, checked=False):
    """value 之下屬於路徑欄位的字串。"""
    if isinstance(value, str):
        return [value] if checked else []
    if isinstance(value, dict):
        return [s for k, v in value.items()
                for s in strings(v, (checked or bool(PATH_KEY.search(k))) and not TEXT_KEY.search(k))]
    if isinstance(value, list):
        return [s for v in value for s in strings(v, checked)]
    return []


def holds_data(path):
    """path 本身或它的上層資料夾，底下直接有 REALDATA。"""
    try:
        here = os.path.abspath(path)
        while True:
            if os.path.isdir(os.path.join(here, REAL)):
                return True
            parent = os.path.dirname(here)
            if parent == here:
                return False
            here = parent
    except (OSError, ValueError):
        return False


def data_below(path):
    """path 底下一層或兩層內有 REALDATA（從這裡往下搜尋會掃到它）。"""
    try:
        if os.path.isdir(os.path.join(path, REAL)):
            return True
        with os.scandir(path) as entries:
            return any(e.is_dir() and os.path.isdir(os.path.join(e.path, REAL)) for e in entries)
    except (OSError, ValueError):
        return False


def blocked(payload):
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else ""
    if "toolCall" in payload:
        call = payload.get("toolCall") or {}
        name, args = str(call.get("name", "")), call.get("args") or {}
        spaces = [w for w in payload.get("workspacePaths") or [] if isinstance(w, str)]
        where = [cwd, spaces]
        pattern_is_path = name.lower().startswith("find")
        places = [p for p in [cwd, *spaces] if p]
        if name == "run_command" and any(holds_data(p) or data_below(p) for p in places):
            return True  # 含真實資料的專案：agy 不得執行任何指令，只能讀寫程式檔
        if SEARCH_TOOL.search(name) and any(data_below(p) for p in strings(args) or places):
            return True  # 從含 REALDATA 的資料夾往下搜尋會掃到它；請改在子資料夾內搜尋
    else:
        name, args = str(payload.get("tool_name", "")), payload.get("tool_input") or {}
        where = [cwd]
        pattern_is_path = name == "Glob"
        command = " ".join(str(v) for k, v in args.items() if k in ("command", "cmd", "script"))
        if command and RECURSIVE.search(command) and cwd and (holds_data(cwd) or data_below(cwd)):
            return True  # 在含真實資料的專案內，遞迴列出或搜尋的指令會掃到 REALDATA；請改用搜尋工具
    if hit(where, True) or hit(args, False):
        return True
    return pattern_is_path and any(hit(v, True) for k, v in args.items() if k.lower() == "pattern")


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
        is_agy = "toolCall" in payload
        deny = blocked(payload)
    except Exception:  # 護欄壞掉時寧可全擋
        is_agy, deny = False, True
        sys.stdout.write(json.dumps({"decision": "deny", "reason": REASON, "hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": REASON}}))
        return 0
    if is_agy:
        out = {"decision": "deny", "reason": REASON} if deny else {"decision": "ask", "reason": "realdata-guard: ok"}
        sys.stdout.write(json.dumps(out, ensure_ascii=True))
    elif deny:
        sys.stdout.write(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": REASON}}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
