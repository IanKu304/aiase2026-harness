# Sprint Contract — agy guard、PreToolUse hook、skill 同步

- **Task ID**: guard_and_sync
- **Target Files**: `scripts/agy_guard.py`、`scripts/claude_hook_agy_gate.py`、`scripts/sync_claude_skills.py`（只可新增/修改這三個）
- **Read-only**: `tests/`、`docs/`、`claude_overlays/`、`skills/`、`rules/`、`scripts/harness_check.py`
- **Verification Command**: `python -m pytest tests -q`
- **Deps**: Python stdlib only。每支腳本有 `main(argv: list[str] | None = None) -> int`，`if __name__ == "__main__": sys.exit(main())`。不准 bare except、不准吞錯誤，函式有型別註記。stdout 開頭 reconfigure 成 utf-8。

## 1. `agy_guard.py` — 受保護路徑守門員（讓 tests/ 對委派對象真正唯讀）
`python agy_guard.py [--root DIR] [--protect REL ...] -- <command> [args...]`
- `--root` 預設 cwd；`--protect` 可重複，預設 `tests` 與 `docs/product-specs`（相對 root，不存在就略過）。
- 執行前：快照受保護目錄下所有檔案（遞迴，略過 `__pycache__`、`.pytest_cache`）→ {posix 相對路徑: bytes}。
- 用 `subprocess.run`（不經 shell）執行 command，stdout/stderr 直接傳給使用者（不捕捉）。`command[0]` 先用 `shutil.which` 解析；找不到 → 印 `[GUARD-ERROR] command not found: <name>`，exit 127。`--` 後沒有指令 → exit 2。
- 執行後比對：被修改、被刪除、新增的檔案都算違規。**還原**：修改/刪除者寫回快照內容（必要時重建目錄），新增者刪除。
- 有違規：每檔印一行 `[GUARD-FAIL] protected path changed: <posix 相對路徑> (restored)`，exit 3（不論 command 的 exit code）。
- 無違規：印 `[GUARD-PASS]`，exit 為 command 的 exit code。

## 2. `claude_hook_agy_gate.py` — Claude Code PreToolUse(Bash) hook
- 從 stdin 讀 JSON（`{"tool_name": "Bash", "tool_input": {"command": "..."}}`）。JSON 壞掉或非 Bash → exit 0（不阻擋）。
- 若 command 中含有 agy 的 headless 呼叫（`agy` 或 `agy.exe` 作為指令詞，出現在開頭或 `;`、`&&`、`||`、`|`、`(` 之後，且其參數含 `-p` 或 `--print`），且**同一個 command 字串沒有 `--mode plan`**，且**沒有經過 `agy_guard.py`** → 在 stderr 印出含 `agy_guard.py` 字樣的說明（告訴 Claude 正確寫法），exit 2（阻擋）。
- 其他情況 exit 0：`agy models`、`agy --version`、`--mode plan` 的唯讀 reviewer、經由 agy_guard.py 的呼叫、指令中只是字串提到 agy（例如 `echo "agy -p"`、`grep agy file`）。
  - 判斷規則：先移除單引號與雙引號包起來的內容，再做指令詞比對。

## 3. `sync_claude_skills.py` — A02 skills → `~/.claude/skills`
`python sync_claude_skills.py [--src DIR] [--dst DIR] [--overlays DIR] [--check]`
- 預設：`--src` = 本 plugin 的 `skills/`；`--dst` = `~/.claude/skills`；`--overlays` = 本 plugin 的 `claude_overlays/`。
- 對照表（寫死在腳本常數 `SKILL_MAP`）：`agentopt-token-router`→同名、`aiase-2026-orchestrator`→同名、`caveman-mode`→`caveman`、`harness-consistency-guardian`→同名、`sprint-contract-auditor`→同名。其他 skill（含 dst 中的 `agy-delegate`、`grill-me`）不碰。
- 產生內容規則（逐檔，複製整個 skill 目錄的所有檔案；對 `SKILL.md` 套轉換）：
  1. 若 frontmatter 的 `name:` 行與目標名稱不同，改成 `name: <目標名稱>`。
  2. 若 `<overlays>/<目標名稱>.md` 存在：在第一個 `# ` 開頭的標題行之後的那個空行之後，插入 overlay 原文，再接一個空行。（overlay 不以換行結尾時補一個。）
  3. 換行一律輸出 `\n`。
- 預設模式：寫入 dst，每個有變動的 skill 印 `[SYNC] <目標名稱> updated`，沒變動不印，exit 0。
- `--check`：不寫檔；有差異（含 dst 缺檔）的 skill 印 `[DRIFT] <目標名稱>`，有任何 drift → exit 1，否則印 `[SYNC-OK]` exit 0。
- src 缺 SKILL_MAP 中的 skill → 印 `[SYNC-ERROR] missing source: <name>`，exit 2。

## Review round 1 修訂（優先於上文）
- **agy_guard**：
  - 執行與比對/還原必須包在 `try/finally`，command 拋例外或 KeyboardInterrupt 時仍要比對並還原（之後再重拋或回傳 130）。
  - `--protect` 解析後若不在 root 底下（如 `../x`、絕對路徑在外）→ 印 `[GUARD-ERROR]`，exit 2，**不執行 command**。
  - 快照與還原都不跟隨 symlink；還原前確認目標路徑 resolve 後仍在 root 底下。
- **hook**：
  - 分段符號再加上換行。對每一段各自判斷：該段是 agy headless 呼叫，且該段沒有 `--mode plan`，且該段不是經由 `agy_guard.py` 執行 → 阻擋。（不再用整串字串做子字串判斷。）
  - 指令詞允許帶路徑與環境變數前綴：`/c/x/bin/agy.exe -p`、`C:/x/agy -p`、`FOO=1 agy -p` 都算 agy 呼叫。
  - `bash -c` / `sh -c` / `powershell -Command` / `pwsh -Command` 的引號參數：對其內容遞迴套用同規則。
- **stdout reconfigure**：只接住 `AttributeError`、`OSError`、`ValueError`（可略過，不算吞錯）；其他地方仍不准吞錯。
- 分段必須 quote-aware（引號內的 `;`、換行不分段）。「經由 agy_guard.py」的定義：該段原文中 `agy_guard.py`（可在引號內的路徑裡）出現在 agy 指令詞**之前**。agy 的 prompt 字串裡提到 agy_guard.py 不算。
