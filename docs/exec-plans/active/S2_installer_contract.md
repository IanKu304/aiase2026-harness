# Sprint Contract S2 — 一鍵安裝器（Claude Code + agy adapter）

- **Task ID**: s2_installer
- **Depends on**: s1_restructure
- **依據**: `docs/design-docs/ARCHITECTURE.md` §3、§4、§5
- **範圍外**: codex / cursor / hermes adapter（S3）、clinical pack 安裝（S4，但 `--packs` 參數要先能解析）

## 1. 可寫入的檔案

`install.py`、`install.ps1`、`install.sh`、`harness/**`、`adapters/claude-code/adapter.py`、`adapters/antigravity/adapter.py`、`tests/test_installer*.py`（新增）、`tests/fixtures/installer/**`（新增）。其他一律唯讀。

## 2. 行為規格

依 ARCHITECTURE §3 實作，以下為補充與硬性要求：

1. **全部 I/O 以 `--home` 為根**。測試不得觸及真實家目錄；`Context.home` 以外的路徑寫入一律視為 bug。
2. **佔位符**：`{{RUNTIME_HOME}}` 在寫入目的地時替換為 `ctx.runtime_home` 的正斜線絕對路徑。
3. **Runtime home 內容**：`guards/`（core/guards 全部）、`scripts/`（agy_guard.py、harness_check.py）、`manifest.json`、`backups/`。
4. **Claude adapter**：
   - `detect`：`<home>/.claude/` 存在。
   - `ManagedBlock(<home>/.claude/CLAUDE.md, core/rules/CLAUDE.global.md)`。
   - Skills：`core/skills/*` → `<home>/.claude/skills/<目標名>`，套用 `SKILL_MAP` 與 overlays（重用 `core/scripts/sync_skills.py` 的轉換函式，不得複製貼上邏輯）。
   - `MergeJson(<home>/.claude/settings.json, settings.fragment.json)`，含舊路徑遷移（§3.3）。
5. **agy adapter**：
   - `detect`：`<home>/.gemini/` 存在。
   - `MergeJson(<home>/.gemini/config/hooks.json, hooks.template.json)`：該檔頂層 key 為 hook 群組名（如 `realdata-guard`），以群組名整組取代。
   - `ManagedBlock(<home>/.gemini/GEMINI.md, core/rules/AGENTS.md)`。
6. **摘要**：結束時印出每個 agent 一行：`[<agent>] installed | skipped (not detected) | rules-only`，加上能力對照表中該 agent 的護欄狀態。
7. **install.ps1 / install.sh**：找 `python`（Windows 再試 `py -3`），版本 < 3.10 → 印錯誤並 exit 1；否則原樣轉傳參數給 `install.py`。不帶參數執行時即為互動式一鍵安裝。
8. stdlib only；`main(argv=None) -> int`；型別註記；不准 bare except；寫檔一律 UTF-8、`\n`。

## 3. 驗收

| ID | 檢查 | 條件 |
|---|---|---|
| S2-C01 | 全部測試 | `python -m pytest tests -q` → 0 failed |
| S2-C02 | 乾淨安裝 | tmp HOME（含空的 `.claude/`、`.gemini/`）→ `install.py --home H --yes` exit 0；hooks 指向 `H/.aiase-harness/guards/` 且檔案存在 |
| S2-C03 | 冪等 | 連跑兩次，第二次所有目的地檔案 sha256 不變，摘要顯示 0 changes |
| S2-C04 | 保留使用者內容 | fixture settings.json 含使用者自訂的 allow、`agentPushNotifEnabled`、非受管 hook → 安裝後全數仍在，且順序不變 |
| S2-C05 | 舊路徑遷移 | fixture 含指向 `A02_aiase-harness/scripts/claude_hook_agy_gate.py` 與 `~/.claude/hooks/realdata_guard.py` 的 hook → 安裝後只剩新路徑，且不重複 |
| S2-C06 | dry-run | `--dry-run` 後 tmp HOME 的檔案樹 hash 與執行前完全相同 |
| S2-C07 | 解除安裝 | 安裝 → `--uninstall` → 檔案樹 hash 與安裝前完全相同（含 CLAUDE.md 受管區塊外的內容） |
| S2-C08 | 失敗回滾 | 以 monkeypatch 讓第 N 個 action 拋例外 → exit ≠ 0，檔案樹 hash 回到安裝前 |
| S2-C09 | 未偵測到的 agent | 只有 `.claude/` → agy 顯示 skipped，exit 0 |
| S2-C10 | 去敏 | `python core/scripts/sensitive_scan.py` exit 0 |

## 4. Gate（使用者）

S2 測試全綠後，由使用者決定是否在本機實機切換：`install.ps1 --dry-run` → 檢視 → 安裝 → Claude 以一個應被 `agy_gate` 擋下的呼叫、agy 以一個應被 `readonly_guard` 擋下的呼叫驗證。通過才退役 A02。

---

## 修訂 v2（2026-11-19，優先於上文）

### A. 拆成兩段（防止 Generator 自己寫會過的測試）

| 段 | 執行者 | 可寫入 | 唯讀 |
|---|---|---|---|
| **S2a 驗收測試** | agy（獨立一次委派） | `tests/test_installer.py`、`tests/fixtures/installer/**` | 其他全部 |
| **S2b 實作** | agy（另一次委派） | §1 清單中**除了** tests 以外的檔案 | `tests/`（agy_guard 保護）、`docs/` |

S2a 完成後由 Claude 審查並凍結 criteria_hash；S2b 不得修改任何測試。

### B. 黑箱介面（S2a 只能透過這個介面測試，不得 import `harness/` 內部模組）

```
python install.py --home H [--yes] [--agents auto|claude,agy] [--packs clinical]
                  [--local-dir DIR] [--dry-run] [--uninstall]
```

- `--local-dir`：使用者本機設定所在目錄，預設 `<repo>/local`。測試一律傳 tmp 目錄。
- exit code：`0` 成功；`1` 執行失敗（已回滾）；`2` 參數錯誤（例如未知的 agent 名稱）。
- 非互動：未加 `--yes` 且 stdin 不是 TTY → 印 `[ERROR] use --yes for non-interactive install`，exit 2，不寫任何檔案。
- 輸出格式（逐行，測試可比對）：
  - 每個 agent 一行：`[claude] installed`、`[agy] skipped (not detected)`，或 dry-run 時 `[claude] would install`。
  - 最後一行：`[SUMMARY] <n> changes`（n = 實際改變內容的目的地檔案數；dry-run 時為「將會改變」的數量）。
  - 警告：`[WARN] ...`。
- **故障注入（僅供測試）**：環境變數 `AIASE_HARNESS_FAIL_AT=N` → 在執行第 N 個 action（從 1 起算）之前拋出例外。必須走正常的回滾流程，exit 1。
- `--packs clinical`：S2 只需能解析並在摘要印 `[WARN] pack 'clinical' not implemented yet`；未知 pack → exit 2。

### C. 補充行為

1. **敏感專案清單**：`<local-dir>/sensitive_workspaces.json` 存在 → 複製到 `<runtime_home>/guards/sensitive_workspaces.json`（`readonly_guard` 從自己所在目錄讀它）。不存在 → 印 `[WARN] sensitive_workspaces.json not found in local dir; readonly_guard will have no sensitive projects`，安裝照常進行。
2. **舊 allow 條目遷移**：`permissions.allow` 中含 `A02_aiase-harness` 的字串一律移除（由 fragment 的新條目取代）。
3. **Skills 目的地已存在**：同名 skill 目錄已存在且內容不同 → 先備份再覆蓋；uninstall 時還原備份。`SKILL_MAP` 沒列到的 skill 以原名安裝。
4. **Runtime home 不得包含** `last_payload.json`、`__pycache__/`。
5. **hooks.json（agy）的群組取代**：只取代 template 中出現的群組名（`readonly-guard`、`realdata-guard`）；其他群組保持原樣。

### D. S2a 測試必須涵蓋（每項至少一個測試函式，名稱含括號中的 ID）

C02 乾淨安裝（含 hook 路徑存在、`{{RUNTIME_HOME}}` 已替換）、C03 冪等、C04 保留使用者內容與順序、C05 舊路徑遷移（含 C.2 的 allow）、C06 dry-run 不寫檔、C07 uninstall 還原、C08 故障注入回滾（至少 N=1 與 N=最後一個附近各一）、C09 未偵測 agent、C11 敏感清單複製與缺檔警告、C12 非互動未加 `--yes`、C13 未知 agent/pack 回 exit 2、C14 CLAUDE.md 受管區塊外的使用者文字在安裝與解除安裝後都不變、C15 同名 skill 備份與還原。

- 「檔案樹 hash」= tmp HOME 下所有檔案的（posix 相對路徑, sha256）排序後清單。
- fixtures 放 `tests/fixtures/installer/`；每個測試複製 fixture 到 `tmp_path`，不得共用可變狀態。
- 測試透過 `subprocess.run([sys.executable, "<repo>/install.py", ...])` 呼叫。
- 在 `install.py` 不存在時，所有測試必須 **fail 或 error**，不得 skip 或 pass。

### E. 追加驗收

| ID | 檢查 |
|---|---|
| S2-C11 | 敏感清單：有檔時複製到 runtime guards；無檔時印 WARN 且 exit 0 |
| S2-C12 | 非 TTY 且無 `--yes` → exit 2、HOME 檔案樹不變 |
| S2-C13 | `--agents foo` 或 `--packs foo` → exit 2 |
| S2-C14 | CLAUDE.md 受管區塊外文字逐位元組不變 |
| S2-C15 | 同名 skill 被備份，uninstall 後逐位元組還原 |
| S2-C16 | S2b 完成後 `tests/` 的 sha256 與 S2a 凍結時相同 |

### F. S2a 後的 Planner 決定（2026-11-19，回應 Test Author 提出的歧義）

1. **冪等包含 manifest**：0 changes 時不得重寫任何檔案，包括 `manifest.json`（不得因時間戳而變動）。
2. **故障注入的 action 數**：`--dry-run` 必須在 `[SUMMARY]` 之前印一行 `[PLAN] <k> actions`（k = 實際安裝時會執行的 action 總數，k ≥ 2）。`AIASE_HARNESS_FAIL_AT=N` 中 N > k 時不注入故障。
3. **輸出串流**：agent 行、`[PLAN]`、`[SUMMARY]` 一律 stdout；`[WARN]`、`[ERROR]` 可在 stdout 或 stderr。
4. **受管區塊與位元組還原**：安裝時區塊附加在檔尾（原檔非空且不以 `\n` 結尾時，先補一個 `\n` 分隔）。uninstall 必須讓檔案逐位元組回到安裝前（manifest 記錄安裝前的內容或其備份）；安裝前檔案不存在者，uninstall 刪除該檔。
5. **換行**：安裝器寫出的文字一律 `\n`；測試比對 repo 內的文字時會先把 CRLF 正規化。
6. **回滾可觀察**：故障注入觸發時，stdout 必須印 `[ROLLBACK] <m> actions reverted`，m = 在失敗前已執行的 action 數（= N−1）。
7. **hook 條目完整相等**：合併後的受管 hook 條目必須與（替換佔位符後的）fragment/template 條目**整個物件相等**（含 `matcher`、`timeout`、`onFailure`），且每個受管條目恰好出現一次。
9. **runtime home 內不得有任何時間戳或非確定性內容**（覆蓋 ARCHITECTURE §3.3 的 `backups/<timestamp>/`）：
   - 備份路徑為 `backups/<目的地相對於 HOME 的 posix 路徑>`。
   - 同一目的地只保留**第一次**安裝前的原始備份；重新安裝/升級時不得覆寫它（uninstall 永遠還原到最初狀態）。
   - `manifest.json` 只含確定性欄位（例如 repo commit、action 清單、sha256、備份路徑），以排序鍵輸出。兩次在相同起始狀態上的獨立安裝必須產生逐位元組相同的 HOME 檔案樹。
10. **舊路徑辨識要正規化**（2026-11-19 以真實設定實測發現）：判斷 hook/allow 是否屬於舊版時，先把 command 中的 `\` 換成 `/`、展開 `~` 與 `$HOME` 為 `--home` 的 posix 路徑，Windows 上不分大小寫比對。舊版位置至少包含：`<home>/.claude/hooks/`、`<home>/.gemini/config/hooks/`、任何含 `A02_aiase-harness` 的路徑。舊 realdata hook 帶 `onFailure: block`，遺漏遷移會在舊檔刪除後擋死所有工具呼叫。
11. **寫入安全**（reviewer 第 1 輪）：所有寫檔採「同目錄暫存檔 → `os.replace`」；undo 紀錄在寫入**之前**登記；`KeyboardInterrupt` 也要觸發回滾後以 exit 130 結束。所有目的地與備份路徑（含 uninstall 讀 manifest 時）resolve 後必須在 `--home` 之內且不等於 `--home` 本身；CopyTree 不跟隨、不建立 symlink。
12. **遷移以單一 hook 為單位**：只移除 matcher 條目中屬於舊版/受管的 hook；條目內其他 hook 保留，條目因此變空才刪除條目。`$HOME` / `~` 只在路徑段開頭展開。
8. **env 衝突**：目的地 `env` 已有同名但不同值的 key → 保留原值，印 `[WARN] env <KEY> kept existing value`。

### F.13 Runtime-home placeholder in copied text (S2c, 2026-11-20)
- Source text that references harness scripts uses `{{RUNTIME_HOME}}` (e.g. `python "{{RUNTIME_HOME}}/scripts/agy_guard.py" ...`), never the A02 path or a hardcoded user home.
- The installer substitutes `{{RUNTIME_HOME}}` with the runtime home posix path in: ManagedBlock text (CLAUDE.global.md, AGENTS.md) and every UTF-8 text file (`.md`) in skill trees produced by `sync_skills.build_expected_files` (including overlays). Binary or non-UTF-8 files are copied byte-for-byte.
- Substitution happens before change detection and hashing, so reinstall is still 0 changes.
- Acceptance: S2-C17 (`tests/test_installer.py::test_c17_*`) plus all existing tests.

### F.14 Antigravity plugin with skills (S2d, 2026-11-20)
- The antigravity adapter installs one CopyTree at `~/.gemini/config/plugins/aiase-harness/` (expected_files, deterministic):
  - `plugin.json`: `{"name": "aiase-harness", "description": "AIASE dual-agent harness skills (installed by aiase-harness)"}` + newline, indent 2.
  - `skills/<name>/**` for core skills except Claude-only ones (`agy-delegate`, `grill-me`), using repo source names (no SKILL_MAP renames, no Claude overlays).
  - With `--packs clinical`: also `skills/<name>/**` from `packs/clinical/skills/` and `rules/EHR_PROCESSING.md` from `packs/clinical/rules/`.
  - `.md` files get `{{RUNTIME_HOME}}` substitution (F.13); `__pycache__` excluded.
- Rules for agy remain in `~/.gemini/GEMINI.md` (managed block); the plugin carries no AGENTS.md.
- The clinical warning becomes `[WARN] pack 'clinical': only skills and rules are installed; data_gateway not implemented`.
- Other directories under `plugins/` are never touched; uninstall removes the plugin dir and any parent it created.
- Cutover: A02 declares the same plugin name; retire A02 right after installing.
- Acceptance: S2-C18 (`tests/test_installer.py::test_c18_*`) plus all existing tests.
