---
name: agy-delegate
description: 把寫 code、執行指令、大量讀檔、重複性編輯委派給 Antigravity CLI (agy) 的 Gemini 模型，Claude 只負責規劃與驗收。使用者說「交給 agy / antigravity / gemini 做」「委派」「省 token」，或 Claude 即將寫超過 ~20 行實作、跑長時間任務時使用。
---

# Antigravity Delegation (Claude = Planner, agy = Generator)

## 何時委派
| 委派 | 不委派 |
|---|---|
| 寫/改 code、重構、補測試 | 架構決策、規格變更 |
| 跑訓練、資料處理、長指令 | 評估標準/測試本身（tests/ 對 agy 唯讀） |
| 大量讀檔、搜尋、格式轉換、摘要 | secrets、憑證、.env |
| 結果可用測試/指令驗證 | < 20 行的小修（直接做比較便宜） |

## 步驟
1. **先寫 Sprint Contract**（給自己看，也放進 prompt）：目標檔案、驗證指令、≥2 個邊界案例、禁止修改的路徑。
2. **確認可回滾**：`git status` 乾淨或先 commit。非 git 目錄 → 不加 `--dangerously-skip-permissions`，改用 `--mode accept-edits` 並先問使用者。
3. **組 prompt（自給自足，agy 看不到本對話）**，固定結尾：
   `完成後只回傳：(1) 一段結論 (2) 改動檔案清單 (3) 驗證指令輸出最後 10 行 (4) 未解決問題。不要貼除錯過程。不要修改 tests/ 與 docs/product-specs/。`
4. **呼叫**（從專案根目錄，Bash tool）。寫入型呼叫**一律包 `agy_guard.py`**。這是硬性要求：PreToolUse hook 會擋下沒包的 `agy -p`，只有 `--mode plan` 的唯讀 reviewer 例外。
   ```bash
   python "C:/Users/user/.gemini/config/plugins/A02_aiase-harness/scripts/agy_guard.py" -- agy -p "<prompt>" --add-dir "<專案絕對路徑>" --model gemini-4-hydrogen-medium --mode accept-edits --print-timeout 1200s
   ```
   - guard 執行前會快照 `tests/` 與 `docs/product-specs/`，執行後若有變動就還原、印 `[GUARD-FAIL] ... (restored)`、exit 3。看到 exit 3 = generator 越界：把它當驗收失敗回饋給 generator。`--protect <相對路徑>` 可加保護目錄。
   - hermes 備援同樣包 guard：`python ".../agy_guard.py" -- hermes chat ...`（hook 只擋 agy，hermes 要靠自律）。
   - **權限模式（2026-11-10 起）**：agy Tool Permission = `always-proceed`（turbo），安全網是全域 hook `~/.gemini/config/hooks.json` → `hooks/readonly_guard.py`。turbo 下實測：
     - 列目錄、`git status/diff/log`、一般 `python`／pytest → 直接執行。
     - 讀檔內容（Get-Content/cat/Select-String）、刪檔、git 寫入、網路、安裝 → hook 拒絕。
     - `hooks/sensitive_workspaces.json` 列出的真實資料專案（例如 `<project-path>`）→ 只放行列目錄與 git 查詢，**其他指令一律拒絕**。新增真實資料專案時提醒使用者把路徑加進去。
   - 因此：一般專案 agy 可以自己跑測試與腳本（仍由 Claude 做最終確定性驗收）。敏感專案 prompt 仍寫「只讀寫檔，不執行指令」，真實資料由使用者或 Claude 跑。
   - **從專案根目錄啟動 agy**（`cd <專案> && ...`），prompt 加「不要加 Set-Location 或 cd」，避免 agy 用錯工作目錄。
   - 委派前專案必須在 git 下且已 commit（turbo 下 git 是唯一的回滾手段）。
   - 若 Tool Permission 被改回 `request-review`：headless 下所有指令被拒；白名單要與指令字串完全一致（前綴無效），hook 的 allow 也無效。此時 prompt 必須禁止 agy 執行指令。
   - 看到 "auto-denied" 或 hook 拒絕：查 `~/.gemini/antigravity-cli/brain/<最新>/.system_generated/logs/chunks/transcript/*.jsonl` 的 `CommandLine`；不要自己改 agy 設定、不要用 `--dangerously-skip-permissions`。
   - 超過 2 分鐘的任務：Bash `run_in_background: true`，等通知，不輪詢。
   - 要結構化結果：加 `--output-format json`（或 `--json-schema <schema>`）。
   - 接續同一任務：`agy -c -p "..."`（延續最近對話）或 `--conversation <id>`。
5. **驗收（不給 generator 自評，不讀 code）**：
   - Claude：測試檔 hash 不變、`git status --short` 無越界、跑驗證指令看最後幾行。
   - 需要品質審查時，開另一個 agy 當 reviewer（唯讀、不同模型）：
     ```bash
     agy -p "你是嚴格的 code reviewer，只讀不改。依下列清單審查 <檔案>：測試是否被規避、bare except、缺型別註記、規格 <貼規格> 是否全部滿足、邊界案例。最後一行輸出 DECISION: SIGNED 或 DECISION: REJECTED - <原因，最多 3 點>。" --mode plan --model gemini-4-argon-medium --print-timeout 300s
     ```
     Claude 只讀 DECISION 那一行；REJECTED 就把原因丟回 generator 重做（最多 2 次）。
   - Claude 親自讀 code 只限：兩次失敗、原因不明、或高風險內容（統計方法、論文數字、資料洩漏）。
6. **失敗**：把最短的錯誤訊息加進 prompt 重送，最多 2 次；之後停下問使用者。

## 模型選擇（`agy models` 查最新清單）
| 任務 | 模型 |
|---|---|
| 格式轉換、搬檔、摘要 | `gemini-3.8-flash-low`（主力：無 thinking，token 最省）；需要一點推理（日期正規化、含引號 CSV、規則判斷）或 flash-low 驗收失敗 → `gemini-4-hydrogen-low` |
| 一般 coding、測試 | `gemini-4-hydrogen-medium`（預設，2026-11-18 起）；備用 `gemini-3.8-flash-medium` |
| 困難除錯、跨檔重構 | `gemini-3.8-flash-high` 或 `gemini-4-argon-medium` |
| 很難且值得 | `gemini-4-argon-high` |

> 2026-11-16 小型 benchmark（3 個簡易任務 × 3 次，全部 9/9 通過，中位數 output+thinking token）：flash-low 88、hydrogen-low 250、hydrogen-medium 414、flash-medium 459。任務太簡單，無法區分能力差異。注意：benchmark 不可用 `--mode plan`，否則模型只交計畫不交答案。
> 2026-11-18 真實 coding benchmark（CSV 解析修 bug／跨檔功能＋CLI／TokenBucket 從零實作，隱藏測試，各 3 輪）：兩者隱藏測試皆 57/57 全過、皆未動 tests/。中位數 hydrogen-medium vs flash-medium：output token 6.4k vs 28.3k、input 44k vs 143k、耗時 56s vs 278s；flash 有 1 次 600s 逾時。→ 預設改 hydrogen-medium。

## 長 prompt 一律寫成檔案
prompt 超過幾行就先寫成 UTF-8 檔（放 scratchpad），避免 shell 引號與編碼問題：
`agy -p "$(cat <prompt檔>)" ...`；hermes 用 `--query-file <prompt檔>`。同一個檔案兩邊共用，切換備援不必重寫。

## 備援：hermes（agy 失敗時自動切換）
**觸發條件**（任一）：agy 結束碼 ≠ 0 且 `AGY_ERROR` 為 `retryable:false`、配額/rate limit、`--print-timeout` 逾時（結束碼 3）、同一任務 agy 已重試 2 次。
**不觸發**：驗收失敗（那是實作問題，把錯誤回饋給同一個 generator 重做）。

```bash
hermes chat --query-file <prompt檔> --oneshot -Q --in "<專案絕對路徑>"
```
- 已驗證（2026-11-10）：headless 可寫檔、中文路徑正常。預設模型 `gemini-flash-lite-latest`（Google AI Studio）；寫 code 建議加 `-m gemini-flash-latest`，看 `hermes model` 可用清單。
- 需要的 skill 用 `-s <name>` 預載；專案 `.agents/skills` 需先由使用者 `hermes skills trust`。
- 不加 `--yolo`（等同跳過所有授權）。驗收方式與 agy 相同（Claude 只跑確定性檢查）。
- hermes 也失敗 → 停下回報使用者，不再往下委派。
- 深度限制 = 1：agy 與 hermes 都不得再委派。

## 已知陷阱（Windows / 中文路徑）
- 專案 `.agents/hooks.json` 的 hook 在 `.agents/` 內執行：腳本路徑要寫 `../scripts/x.py`，且 Python hook 一律 `python -X utf8 ...`。否則 hook 的錯誤訊息以 Big5 輸出，agy 會以 `proto: ... contains invalid UTF-8` 崩潰。
- 看到 `invalid UTF-8`：查 `~/.gemini/antigravity-cli/brain/<對話>/.system_generated/logs/chunks/transcript/*.jsonl` 哪一行出現 `efbfbd`，通常是 hook 或指令輸出。
- 全域 hook `~/.gemini/config/hooks.json` → `hooks/readonly_guard.py`（有 39 個測試）：**headless `-p` 模式下 hook 只有 `deny` 生效**；`allow`（含 `permissionOverrides`）仍被 soft-deny（agy 1.5.3 實測）。所以 headless 下列目錄、git 查詢照樣會被擋，要靠 prompt 禁止 agy 執行指令。它的價值是 deny 清單：擋讀檔內容、刪檔、git 寫入、網路、安裝，在 turbo／agent-decides 模式下也照擋。最後一次的 payload 存在 `hooks/last_payload.json` 供除錯。
