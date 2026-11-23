# aiase-harness

可攜式的雙代理 harness：Claude 負責規劃與驗收，Generator（Antigravity `agy`、Codex、Hermes／本機 LLM）負責實作。harness 用 PreToolUse 護欄、Sprint Contract 和機械化檢查（`harness_check.py`）把關。

## 一鍵安裝

需要 Python ≥ 3.10，只用標準函式庫。

```powershell
.\install.ps1 --dry-run   # 先看會改哪些檔案
.\install.ps1             # 互動式安裝（非互動環境加 --yes）
```

macOS／Linux 改用 `./install.sh`，參數相同。

| 參數 | 說明 |
|---|---|
| `--agents auto` | 預設值。依家目錄裡的資料夾偵測已安裝的 agent；也可以明確指定，例如 `claude,agy,codex,cursor,hermes` |
| `--packs clinical` | 加裝臨床／EHR 領域的 skills 與規則 |
| `--local-dir DIR` | 放本機私密設定的資料夾，預設是 `local/`，例如 `sensitive_workspaces.json` |
| `--dry-run` | 只列出變更，不寫入任何檔案 |
| `--uninstall` | 用安裝前的備份逐位元組還原 |

安裝是冪等的，重跑沒有變更時會印 `[SUMMARY] 0 changes`。每次寫入都是原子操作，而且只會寫在 `--home` 之內。中途失敗或按 Ctrl+C 會自動回滾。

## 各 agent 會裝到哪裡

| Agent | 規則 | Skills | 機械化護欄 |
|---|---|---|---|
| Claude Code | `~/.claude/CLAUDE.md` 受管區塊 | `~/.claude/skills/` | ✅ `settings.json` PreToolUse hooks |
| Antigravity (`agy`) | `~/.gemini/GEMINI.md` 受管區塊 | `~/.gemini/config/plugins/aiase-harness/` | ✅ `~/.gemini/config/hooks.json` |
| Codex | `~/.codex/AGENTS.md` 受管區塊 | `~/.agents/skills/` | ❌ 僅規則 |
| Cursor | `~/.cursor/rules/aiase-harness.mdc` | — | ❌ 僅規則 |
| Hermes | `<HERMES_HOME>/SOUL.md` 受管區塊 | `<HERMES_HOME>/skills/aiase-harness/` | ⚠️ 僅規則；委派時改用 `agy_guard.py` 包裝 |

各安裝位置的官方文件來源和查證說明，請見 [`docs/design-docs/ARCHITECTURE.md`](docs/design-docs/ARCHITECTURE.md) §5。

守門腳本和工具腳本會裝在 `~/.aiase-harness/`，安裝前的備份與 manifest 也放在這裡：

- `guards/`：`claude_hook_agy_gate.py`、`readonly_guard.py`、`realdata_guard.py`
- `scripts/`：`agy_guard.py`、`harness_check.py`

## 本機私密設定

`local/` 底下除了 `*.example*` 範本檔，其餘都被 git 忽略：

- `local/sensitive_workspaces.json`：列出真實資料專案的路徑。agy 在這些專案裡只能列目錄和查 git。可以從 `local/sensitive_workspaces.example.json` 複製一份來改。
- `local/denylist.txt`：給 `core/scripts/sensitive_scan.py` 使用的禁用字串，一行一個。

修改這些設定後要重跑安裝。不要直接改 `~/.aiase-harness/` 裡的副本，下次安裝時會被覆蓋。

## 開發

```powershell
python -m pytest tests -q
python core/scripts/harness_check.py .
python core/scripts/sensitive_scan.py
```

- 需求：[`docs/product-specs/PRD_SPEC.md`](docs/product-specs/PRD_SPEC.md)
- 架構：[`docs/design-docs/ARCHITECTURE.md`](docs/design-docs/ARCHITECTURE.md)
- Sprint Contract：[`docs/exec-plans/active/`](docs/exec-plans/active/)
- 進度：`feature_list.yml`、`agent-progress.txt`

## 已知限制

- Codex、Cursor、Hermes 目前只安裝規則和 skills，沒有安裝 PreToolUse 護欄。
- `packs/clinical/data_gateway/` 目前只有設計稿。
- `realdata_guard` 只要在 code 類參數裡看到 REALDATA 這個字就會擋，即使只是文字或圖表裡提到也一樣。這是刻意的保守設計。
