# PRD — aiase-harness（可攜式雙代理 harness 發行包）

- 狀態：v1 草案（2026-11-18），待使用者 Gate 1 核准
- 擁有者：使用者；PM/Evaluator：Claude；Generator：agy

## 1. Purpose

把目前散在 `~/.claude`、`~/.gemini/config/hooks`、`A02_aiase-harness` 三處的 harness（規則、護欄 hook、skills、驗收流程）整理成**一個獨立 repo**：

1. **一鍵安裝**：新電腦 clone 後執行一行指令，就能把 harness 裝進已偵測到的 agent。
2. **單一真實來源**：每條規則、每支 guard、每個 skill 在 repo 裡只有一份；各 agent 的設定檔由 adapter 產生，不手改。
3. **多 agent 適配**：Claude Code、Antigravity (agy)、Codex、Cursor、本機 LLM / Hermes。
4. **可安全推到個人私有 GitHub**：repo 內不含憑證、密鑰、病人資料、公司專案路徑與名稱。

## 2. 非目標（Non-goals）

- 不自建 agent runtime（不像 OpenClaw/Hermes 自己跑 LLM 迴圈）。本機模型透過 Hermes adapter 當 Generator 接入。
- 不實作 `data_gateway`（目前僅設計稿）；只把設計稿搬進 `packs/clinical/`。
- 不保證 Codex/Cursor 有與 Claude Code 同等的機械化護欄；能力不足處明確標示（見 design doc §5）。

## 3. 使用者故事

| # | 情境 | 期望 |
|---|---|---|
| U1 | 新電腦第一次安裝 | `install.ps1`（或 `install.sh`）偵測 agent → 列出將寫入的檔案 → 確認後安裝，結束時印出摘要 |
| U2 | 更新 harness | `git pull` 後重跑安裝，結果冪等；沒變的檔案不動 |
| U3 | 只想試試 | `--dry-run` 只列出變更，不寫任何檔案 |
| U4 | 移除 | `--uninstall` 只移除本工具寫入的內容，並還原備份 |
| U5 | 醫療專案 | `--packs clinical` 才安裝 EHR / 臨床統計 / XAI skills 與 gateway 設計 |
| U6 | 推到 GitHub 前 | `harness_check` 的 secret/敏感字掃描通過才可 push |

## 4. Budget

- Token：Claude 只寫規格與驗收；實作全委派 agy（flash 級模型）。每個 Sprint 失敗重試上限 2 次。
- 相依：安裝器與 guard 只用 Python 3.10+ 標準函式庫（目前 hook 已依賴 Python，不新增執行環境）。

## 5. Data Strategy（敏感資料）

| 類別 | 處理 |
|---|---|
| `~/.claude/.credentials.json`、`~/.dili_mask_key`、任何 API key | 永不進 repo；`.gitignore` + secret 掃描雙重擋 |
| `sensitive_workspaces.json`、`.gateway.yml` 等含本機路徑的設定 | repo 只放 `local/*.example`；實際檔案在 `local/`（gitignored）或安裝目的地 |
| 專案名稱/路徑（特定磁碟路徑、研究代號） | 從 skills、rules、docs 中抽換為佔位符；掃描清單放 `local/denylist.txt`（gitignored） |
| 列級真實資料 | 與現行規則相同：代理不讀、不列、不搜 |

## 6. Edge Cases

1. 目的地已有使用者手改的 `settings.json` → 只合併本工具管理的條目（帶標記），不覆蓋其他欄位；合併前備份。
2. 舊版安裝指向 A02 路徑的 hook → 安裝時偵測並替換成新路徑，不重複新增。
3. agent 未安裝 → 跳過該 adapter 並在摘要列出，不視為錯誤。
4. Windows 路徑 / Git Bash / PowerShell 混用 → 安裝器內部一律 `pathlib`，寫入 JSON 用正斜線絕對路徑。
5. 安裝中途失敗 → 已寫入的檔案依 manifest 回滾。
6. repo 被移動位置 → 已安裝的 hook 不受影響（guard 複製到 `~/.aiase-harness/`，不直接引用 repo 路徑）。
7. Codex/Cursor 的 hook API 與預期不符 → 降級為「僅規則」，摘要中警告。

## 7. 成功標準（Gate 3）

- 乾淨的暫存 HOME 上：安裝 → 再安裝（無變更）→ 解除安裝（回到原狀）三步全部自動化測試通過。
- 本機實機：Claude Code 與 agy 的 hook 在新路徑下生效（各用一個應被擋的呼叫驗證）。
- `harness_check` 敏感字掃描 0 命中。
- 舊的 `A02_aiase-harness` 可在使用者確認後退役。
