---
name: hermes-delegation
description: 透過 hermes chat -q 把大量、重複、低階任務委派給子模型（本地或雲端），節省 Antigravity 的 token，並指導模型選擇、推理強度與 fallback 策略。
---

# Hermes Delegation Skill

## Trigger（觸發情境）

當對話出現以下任一情況時，啟動此 Skill：

- 使用者要求「委派給 Hermes」、「讓子模型做」、「省 token」
- 任務屬於：**大量讀檔、搜尋、格式轉換、摘要、重複性編輯**
- 使用者詢問 Hermes 的模型選擇、推理強度、本地模型設定

---

## Rules & Constraints（核心原則）

- **不可委派**：架構決策、規格變更、評估標準、涉及 secrets / 憑證的任務
- **任務文字必須自給自足**：Hermes 看不到目前對話，路徑與約束都要寫進 `-q` 引號內
- **最多重試 2 次**：失敗時把短錯誤訊息加進任務文字重送；2 次後停下問使用者
- **深度限制 = 1**：Hermes 不得再委派給其他 agent
- **Hermes 只能在專案資料夾內操作**
- **驗證方式**：用測試、lint 或短指令核查結果，不要自己重讀 Hermes 改過的檔案

---

## Step-by-Step Procedure（標準流程）

### 1. 判斷是否值得委派

| 條件 | 委派 |
|---|---|
| 任務可在專案資料夾內完成 | ✅ |
| 結果可用測試/lint 驗證 | ✅ |
| 任務牽涉架構/規格/secrets | ❌ |
| 小任務（< 5 個檔案、< 30 秒） | 視情況，可能反而更貴 |

---

### 2. 選擇 Hermes 的模型與推理強度

執行 `hermes model` 進入設定精靈。

#### 2a. 選擇提供者

**本機優先（免費、無網路延遲）：**

| 提供者 | 設定方式 | 適合情境 |
|---|---|---|
| **LM Studio**（選 6） | 先在 LM Studio 載入模型並啟動 server（預設 `http://localhost:1234`），Hermes 選此項後輸入 URL | 有 GPU、想完全離線 |
| **Ollama**（選 40 Local models） | 先執行 `ollama pull <model>`，Hermes 選 Local models | 輕量模型、CPU 也能跑 |
| **llama.cpp** 等 | 選 41（Custom endpoint），輸入本機 server URL | 自架推理 server |

**雲端免費/低成本：**

| 提供者 | 選項 | 免費額度 |
|---|---|---|
| Google AI Studio | 16 | 有免費層，付費層限制更寬 |
| Nous Portal | 1（預設） | 免費但有 rate limit |
| Hugging Face | 15 | 部分模型免費 |
| DeepInfra | 35 | Pay-per-use，超便宜 |

> **重要**：Nous Portal 的 `:free` 模型有嚴格 rate limit（每 8–10 分鐘才重置）。遇到 `rate limited — resets in ~ Xm` 就換提供者。

#### 2b. 選擇模型（Flash Lite 優先）

| 任務類型 | 建議模型 |
|---|---|
| 讀檔、摘要、搜尋、格式轉換 | `gemini-flash-lite-latest` 或 Ollama `llama3.2:3b` |
| 需要程式碼理解、重構 | `gemini-flash-latest` 或 Ollama `qwen2.5-coder:7b` |
| 複雜推理（少用，成本高） | `gemini-3.6-flash` 或 `deepseek-r1:7b`（本機） |

#### 2c. 選擇推理強度（Reasoning Effort）

| 強度 | 適合情境 |
|---|---|
| **minimal** | 純機械任務（格式轉換、列檔案） |
| **low** | 讀檔摘要、簡單搜尋 ← **日常委派首選** |
| **medium** | 需判斷的任務（預設值） |
| high+ | 保留給需要深度推理的場合 |

---

### 3. 執行委派指令

```powershell
# 基本格式（在專案根目錄執行）
hermes chat -q "<自給自足的任務描述，包含路徑、約束、輸出格式>"
```

**任務描述撰寫原則：**
- 明確指定檔案路徑（相對於專案根目錄）
- 說明期望的輸出格式
- 要求 Hermes 只回傳：結果摘要、變更檔案清單、任何錯誤
- 加上「只回傳摘要，不超過 10 行」避免輸出過長

**範例：**
```powershell
hermes chat -q "讀取 data/ 下所有 CSV 檔案，統計每個檔案的列數與欄數，輸出為 Markdown 表格，只回傳表格內容"
```

---

### 4. 讓 Antigravity 呼叫 Hermes

在 Antigravity 中輸入：

```
請在終端機執行：hermes chat -q "<任務>"
只回報 Hermes 的輸出，不要自己再讀檔案。
```

若 PATH 有問題（找不到 hermes），在指令前加：
```
$env:PATH += ";C:\Users\user\AppData\Local\hermes\bin"; hermes chat -q "..."
```

---

### 5. 驗證結果

```powershell
# 用測試驗證
pytest tests/ -q

# 用 lint 驗證
ruff check .

# 用短指令抽查
python -c "import json; print(json.load(open('output.json'))['status'])"
```

---

### 6. 失敗重試流程

```
第 1 次失敗 → 把錯誤訊息加進任務文字 → 重試
第 2 次失敗 → 把錯誤訊息加進任務文字 → 重試
第 3 次失敗 → 停止，回報使用者，附上完整錯誤訊息
```

---

### 7. 未來切換到本機模型（無需 API key）

#### Ollama（最簡單）
```powershell
# 1. 安裝 Ollama（若未安裝）
winget install Ollama.Ollama

# 2. 下載模型
ollama pull qwen2.5:7b          # 通用
ollama pull qwen2.5-coder:7b   # 程式碼任務
ollama pull llama3.2:3b        # 輕量，CPU 也能跑

# 3. Hermes 設定：hermes model → 選 40 (Local models) → 選 Ollama
```

#### LM Studio
```
1. 下載 LM Studio（lmstudio.ai）
2. 在 LM Studio 載入模型並點擊「Start Server」
3. hermes model → 選 6 (LM Studio) → Base URL: http://localhost:1234
```

#### llama.cpp（進階）
```powershell
# 啟動本機推理 server 後
hermes model → 選 41 (Custom endpoint) → 輸入 http://localhost:8080
```

---

## Few-shot Examples（範例）

**User:** 幫我用 Hermes 統計 src/ 下所有 Python 檔案的行數
**Agent:**
```
請在終端機執行：hermes chat -q "統計 src/ 下所有 .py 檔案的行數，輸出格式：檔名 | 行數，最後加總，只回傳表格"
只回報 Hermes 的輸出，不要自己再讀檔案。
```

---

**User:** Hermes 一直被 rate limit 卡住，怎麼辦？
**Agent:**
1. 按 Ctrl+C 中斷
2. 執行 `hermes model`
3. 換提供者：選 **16（Google AI Studio）** 並輸入 Gemini API key
4. 模型選 `gemini-flash-lite-latest`，推理強度選 `low` 或 `minimal`
5. 或改用本機 Ollama（選 40），完全無 rate limit

---

**User:** 我想完全不花錢跑 Hermes
**Agent:**
優先順序：
1. **Ollama 本機**（`ollama pull llama3.2:3b`）→ 免費、離線
2. **LM Studio 本機**（有 GPU 時效果更好）→ 免費、離線
3. **Google AI Studio 免費層**（`gemini-flash-lite-latest`）→ 有限額但寬鬆
4. **Nous Portal `:free` 模型**→ 有 rate limit，僅適合低頻任務

---

## 相關指令快查

```powershell
hermes model          # 更換提供者 / 模型 / 推理強度
hermes doctor         # 健康檢查
hermes setup          # 完整設定精靈
hermes chat -q "..."  # 單次非互動查詢（委派用）
ollama list           # 查看已下載的本機模型
ollama pull <model>   # 下載新模型
```
