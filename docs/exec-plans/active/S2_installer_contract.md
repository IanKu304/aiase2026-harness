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
