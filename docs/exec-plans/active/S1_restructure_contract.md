# Sprint Contract S1 — 目錄重構、匯入散落檔案、去敏

- **Task ID**: s1_restructure
- **Depends on**: —
- **Generator**: agy（flash 級）；**Evaluator**: Claude（確定性檢查）+ agy reviewer（`--mode plan`）
- **依據**: `docs/design-docs/ARCHITECTURE.md` §2、§6

## 1. 範圍

依 ARCHITECTURE §6 搬遷表，把檔案放到新位置。

**執行方式（受 agy readonly_guard 限制）**：
- repo 外的來源檔已由 Claude 複製到 `_import/`（gitignored），對應關係：`_import/claude/…` ← `~/.claude/…`、`_import/gemini/hooks.json` ← `~/.gemini/config/hooks.json`、`_import/gemini/hooks/…` ← `~/.gemini/config/hooks/…`、`_import/gemini/plugins/…` ← `~/.gemini/config/plugins/…`。**只能從 `_import/` 取材，不得存取 repo 外任何路徑。**
- 不得執行任何 git 寫入指令（Claude 會在驗收後 `git add -A`，git 會自動偵測改名）。
- 搬檔與刪除舊目錄請寫一支 Python 腳本 `_import/s1_migrate.py` 執行（shutil），不要用 shell 的 rm/mv。`_import/` 本身保留，由 Claude 事後刪除。

額外要求：
1. `core/scripts/sync_skills.py`（原 `sync_claude_skills.py`）的預設 `--src` 改為 `core/skills/`，`--overlays` 改為 `adapters/claude-code/overlays/`。其他行為不變。
2. `adapters/claude-code/settings.fragment.json`：只含 `permissions.allow`、`permissions.deny`、`hooks.PreToolUse`、`env` 四個區塊；hook 的 command 路徑改為佔位符 `{{RUNTIME_HOME}}/guards/<檔名>`，`allow` 中指向 A02 腳本的路徑改為 `{{RUNTIME_HOME}}/scripts/<檔名>`。
3. `adapters/antigravity/hooks.template.json`：同上，command 中的 `hooks/xxx.py` 改為 `{{RUNTIME_HOME}}/guards/xxx.py`。
4. `local/sensitive_workspaces.example.json`：保留 `_comment`，清單值改為 `["D:\\\\path\\\\to\\\\project"]`。
5. 新增 `core/scripts/sensitive_scan.py`（見 §3）。
6. `.gitignore` 已由 Claude 建立；可追加條目，不得刪除既有條目。
7. 去敏：讓 `python core/scripts/sensitive_scan.py` 對整個 repo 0 命中。替換原則：專案路徑 → `<project-path>`；專案代號 → `<project>`；人名 → `<owner>`。**不得**改動規則語意。
8. 每個新的頂層資料夾（`adapters/*`、`packs/clinical`、`local`）放一份簡短的 `README.md`，說明用途（3–8 行）。

## 2. 唯讀與限制

- `tests/`：**只允許**修改 `tests/test_guard_and_sync.py` 第 10–13 行與 `tests/test_harness_check.py` 第 12 行的路徑常數，以符合新位置。其他測試內容不得更動。`readonly_guard` 的測試搬到 `tests/test_readonly_guard.py` 時，只能改 import/路徑。
- `docs/product-specs/`、`docs/design-docs/`、`docs/exec-plans/active/`：唯讀。
- 不得新增第三方相依；不得修改 `harness_check.py` 的檢查邏輯。
- 不得讀取 `local/denylist.txt` 以外的任何 `local/` 檔案；不得把 denylist 的內容寫進任何被追蹤的檔案。

## 3. `core/scripts/sensitive_scan.py` 規格

`python core/scripts/sensitive_scan.py [--root DIR] [--denylist FILE]`
- `--root` 預設為本 repo 根目錄；`--denylist` 預設 `<root>/local/denylist.txt`（每行一個字串，`#` 開頭為註解，空行略過；檔案不存在則只跑內建規則）。
- 掃描目標：`git -C <root> ls-files --cached --others --exclude-standard` 列出的檔案（亦即會被提交的檔案）；略過二進位檔（含 NUL byte）。
- 內建規則（regex）：`sk-ant-[A-Za-z0-9_-]{20,}`、`AIza[0-9A-Za-z_-]{35}`、`ghp_[A-Za-z0-9]{36}`、`-----BEGIN [A-Z ]*PRIVATE KEY-----`、`"(?:access|refresh)Token"\s*:\s*"[^"]{20,}"`。
- denylist 比對：**區分大小寫**的子字串比對（避免 `generic` 之類的誤中）。
- 每個命中印一行 `[SENSITIVE] <posix 相對路徑>:<行號>: <規則名稱或 'denylist'>`。**不印出命中的字串本身**。
- 有命中 → exit 1；無命中 → 印 `[SCAN-OK] <n> files` exit 0；`git` 失敗 → `[SCAN-ERROR]` exit 2。
- stdlib only；具 `main(argv=None) -> int`；型別註記；不准 bare except。
- 測試 `tests/test_sensitive_scan.py`（本 Sprint 由 Generator 新增，屬例外）至少涵蓋：內建規則命中、denylist 命中且輸出不含命中字串、未追蹤但未被 ignore 的檔案也掃到、gitignored 檔案不掃、二進位檔略過、無 denylist 檔案時正常執行。

## 4. 驗收（全部為確定性檢查）

| ID | 檢查 | 指令 / 條件 |
|---|---|---|
| S1-C01 | 既有與新增測試全綠 | `python -m pytest tests -q` → 0 failed，passed ≥ 86 |
| S1-C02 | 去敏 | `python core/scripts/sensitive_scan.py` exit 0 |
| S1-C03 | 舊頂層目錄已清空 | repo 根目錄不存在 `skills/`、`scripts/`、`rules/`、`claude_overlays/` |
| S1-C04 | 搬遷完整 | ARCHITECTURE §6 每一列的「新位置」都存在 |
| S1-C05 | 測試只改了允許的行 | `git diff --numstat -M HEAD -- tests/` 中，兩個既有測試檔的新增行數各 ≤ 4 |
| S1-C06 | repo 外原始檔未動 | `~/.claude/` 與 `~/.gemini/config/` 中被列在 §6 的檔案 mtime 未變（Claude 事前記錄） |
| S1-C07 | harness 機械檢查 | `python core/scripts/harness_check.py .` 無 error |
| S1-C08 | 佔位符正確 | fragment / template 內不含 `A02_aiase-harness`、`C:/Users`、`~/.claude/hooks` |

## 5. 交付回報格式

Generator 只回報：變更檔案清單（`git status --short`）、S1-C01/C02 指令最後 3 行、遇到無法判斷而跳過的項目。不回報除錯過程。
