# 本機資料閘道（Local Data Gateway）設計

狀態：設計稿（2026-11-10），尚未實作
位置：`~/.claude/tools/data_gateway/`（全域工具，所有專案共用一份程式）
適用：任何含病人層級資料的專案，例如 `<project-path>`（`<project>`）

## 0. 全域與專案的分工

| 層級 | 內容 |
|---|---|
| 全域 `~/.claude/tools/data_gateway/` | `gateway.py`、`output_guard.py`、測試、本設計文件 |
| 全域 `~/.claude/settings.json` | allow 執行 gateway；deny `Bash(*ollama run*)`、資料副檔名，以及 Edit/Write 本資料夾 |
| 全域 `~/.dili_mask_key` | HMAC 密鑰，只在本機，不進任何 repo |
| 專案 `<專案>/.gateway.yml` | 宣告 raw data 路徑、ID 欄位、index date 欄位、報告輸出位置 |
| 專案 `<專案>/reports/gateway/` | 產出的彙總報告，雲端可讀 |

`.gateway.yml` 範例（`<project-path>`）：

```yaml
raw_dirs: [<project>, 20261020, data]
id_columns: [CHR_NO, ID_NO]   # 另外仍以 identifier-like 規則自動偵測
index_date: null              # mask 時使用；null 則改用整份資料平移
report_dir: reports/gateway
```

gateway 只能讀 `.gateway.yml` 宣告的路徑；沒有這份設定檔的專案一律拒絕執行。
雲端 agent 不得修改 `~/.claude/tools/data_gateway/`（否則可以改掉抑制規則再執行）。

## 1. 目標與威脅模型

- **雲端模型**（Claude Code、Antigravity/agy）：不能直接讀取任何 raw data 的內容。
- **唯一管道**：本機閘道 `~/.claude/tools/data_gateway/gateway.py`。它只輸出**結構與彙總資訊**，不輸出任何個案資料。
- **要防的情況**：雲端 agent 讀到病人層級資料，例如 ID、日期、某一列的完整內容或極端稀有值。
- **不在範圍內**：本機遭入侵、使用者自己把資料貼進對話。

## 2. 架構

```
raw data (<project>/, data/, 20261020/*.sas7bdat)
   │  ← Claude/agy：Read 與 Bash 皆被 deny（已設定）
   ▼
~/.claude/tools/data_gateway/gateway.py   ← 本機 Python，確定性程式碼（不依賴 LLM 判斷）
   ├─ profile  ：欄位、型別、缺值率、分布（經抑制規則處理）
   ├─ mask     ：遮蔽後的少量樣本列（預設關閉，需手動開啟）
   └─ ask      ：（選用）本機 Ollama 模型閱讀「profile 的輸出」並以自然語言回答
   ▼
reports/gateway/*.json / *.md   ← 只有這一層的產出允許雲端讀取
   ▼
output_guard（輸出前最後一道檢查）：輸出內容命中 ID 或日期格式就整份拒絕
```

**核心原則**：本地 LLM 也**只讀 profile 的彙總結果**，不讀 raw data。
理由：LLM 的行為無法保證，它可能在回答中引用某一筆原始值。
欄位、型別、分布這類資訊用 pandas 就能精確算出，不需要 LLM。

## 3. `profile` 子命令：允許輸出的內容

| 項目 | 規則 |
|---|---|
| 檔案名稱、列數、欄數、檔案大小 | 照實輸出 |
| 欄名、SAS 型別或格式、label | 照實輸出 |
| 缺值率、唯一值數量 | 照實輸出；唯一值數量超過列數的 95% 時標為 `identifier-like` |
| 數值欄 | 輸出 n、mean、sd、p5/p25/p50/p75/p95。**不輸出 min/max**（極端值可能指向特定個人） |
| 類別欄 | 輸出 top-k 類別及其次數；**次數 < 5 的類別併為 `<OTHER>`**；被判為 identifier-like 的欄位不列出任何值 |
| 日期欄 | 只輸出年份範圍（例如 2015–2024）與各年份筆數（同樣套用 <5 抑制）；不輸出完整日期 |
| 文字欄 | 只輸出長度分布，不輸出內容 |
| 欄位間關聯 | 只輸出相關係數矩陣或交叉表；任一格 < 5 時整格顯示 `<5` |

## 4. `mask` 子命令（遮蔽樣本，預設關閉）

- 僅在 `--allow-sample` 時啟用，最多輸出 10 列。
- ID 類欄位：以 `HMAC-SHA256(key, value)[:10]` 取代。key 放在 `~/.dili_mask_key`，只存在本機且不進 git。
  同一個人永遠對到同一個代號，因此仍能檢查 join 是否正確。
- 日期：轉成相對天數（減去該病人的 index date），或整份資料平移同一個隨機天數。
- 數值：加入少量雜訊，或只輸出到分位區間（例如 `Q3`）。
- 自由文字：一律刪除。
- 適用情境：讓雲端 agent 了解欄位的實際長相，以便撰寫程式碼。

## 5. `ask` 子命令（本機 LLM，選用）

- 執行環境：本機 Ollama（已安裝，目前未啟動）與 RTX 4060 Ti 16GB，建議使用 `qwen2.5:14b` 或同級模型。
- 輸入只有 `reports/gateway/*.json`（profile 的結果），不讀 raw data。
- 輸出前一樣經過 output_guard。
- 用途：用自然語言提問，例如「哪些 lab 欄位缺值超過 50%？」。
- 若需要 LLM 直接讀 raw data，屬於另一個風險等級，需另行決定，本設計不涵蓋。

## 6. output_guard（確定性檢查，任一項命中就拒絕整份輸出）

- 身分證格式：`[A-Z][12]\d{8}`
- 7–10 位的連續數字：除非是白名單欄位統計的一部分
- 完整日期：`\d{4}[-/]\d{2}[-/]\d{2}`
- 任何儲存格內容原文出現在輸出中：以 identifier-like 欄位的值做比對

## 7. 權限設定（實作完成後修改 `.claude/settings.json`）

- `allow`：`Bash(python ~/.claude/tools/data_gateway/gateway.py profile *)`、`Read(./reports/gateway/**)`
- `deny`：維持現有規則，並加入 `Bash(*ollama run*)`，避免雲端 agent 繞過閘道直接呼叫本機模型去讀資料。
- 已知副作用：`pyreadstat` 和 `read_sas` 的 deny 規則同時會擋住雲端 agent 執行依賴它們的檢查指令。這是預期行為。

## 8. 驗收條件（Sprint Contract 草稿）

1. `pytest ~/.claude/tools/data_gateway/tests` 全部通過。測試資料只使用 `synthetic/samples/` 的假資料，並刻意放入假身分證、稀有類別與極端值。
2. 測試必須證明：輸出中找不到任何身分證格式、完整日期、min/max，或次數 < 5 的類別。
3. 對 identifier-like 欄位，profile 輸出中不出現它的任何值。
4. output_guard 對植入的假 ID 回傳 exit code ≠ 0。

## 9. 實作分工

- 程式碼可以交給 agy 撰寫：開發與測試只用合成資料，agy 不碰 raw data。
- 在真實資料上的第一次執行由使用者本人操作，並人工檢查第一份 report 後，才開放雲端讀取 `reports/gateway/`。
