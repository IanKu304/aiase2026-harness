---
name: skill-distiller
description: A meta-skill that ingests external resources (YouTube, articles, GitHub), distills them using LLM, and creates new structured Antigravity skills.
---

# Skill Distiller (技能蒸餾器)

這個 Meta-Skill 實作了業界標準的「擷取 $\to$ 蒸餾 $\to$ 儲存」管線 (Ingestion -> Distillation -> Storage)，用來將外部知識與專家經驗轉換為 Antigravity 的標準 Skill。

## 1. 觸發時機 (Trigger)
當使用者提供一段網址 (YouTube、技術文章、GitHub Repo、Paper)，並要求「蒸餾」、「提煉」、「做成 Skill」時，立刻啟動本工作流。

## 2. 工具依賴與自動下載 (Dependencies & Auto-Download)
在開始處理前，檢查環境中是否具備所需的擷取工具。如果缺少，Agent 必須主動將其 Clone 到 `C:\Users\user\.gemini\config\plugins\` 中：
- **yt-dlp**: 用於抓取 YouTube 字幕。(`git clone https://github.com/yt-dlp/yt-dlp.git`)
- **crawl4ai**: 用於抓取複雜或動態網頁。(`git clone https://github.com/unclecode/crawl4ai.git`)
- **fabric**: 用於提供人類與 AI 協同的 Patterns 庫。(`git clone https://github.com/danielmiessler/fabric.git`)

*(註：對於簡單的靜態網頁，可以直接優先使用 Antigravity 內建的 `read_url_content` 工具以求快速。)*

## 3. 標準作業流程 (Workflow)

### 階段一：擷取 (Ingestion)
從來源提取純文字：
- **對於 YouTube 影片：** 使用 `yt-dlp` 工具下載自動字幕。
  - 指令範例：`uvx yt-dlp --write-auto-sub --sub-lang en,zh-Hant --skip-download <URL>`
  - 隨後使用 `view_file` 或 `cat` 讀取下載下來的 `.vtt` 檔案。
- **對於文章 / GitHub：** 優先呼叫 `read_url_content` 工具獲取 Markdown 內容；若遇到反爬蟲或渲染問題，寫一段 Python 腳本調用 `crawl4ai` 來提取純淨文字。

### 階段二：提煉 (Distillation)
作為大語言模型，你需要對提取出的龐雜原始文本進行深度分析，並將其蒸餾成符合 Agent 可讀格式的 Skill。輸出的內容**必須**包含以下結構：

```markdown
---
name: <skill-name-in-kebab-case>
description: <一句話描述這個 skill 的用途>
---

# <Skill Name>

## Trigger (觸發情境)
<Agent 應該在遇到什麼樣的問題或對話時，呼叫並使用這個 Skill？>

## Rules & Constraints (核心原則與限制)
- <專家思維原則 1>
- <不可犯的錯誤 / 反面模式 1>

## Step-by-Step Procedure (標準作業流程)
1. <步驟 1>
2. <步驟 2>

## Few-shot Examples (輸入輸出範例)
**User:** <範例輸入>
**Agent:** <範例輸出與思考過程>
```

### 階段三：儲存與調用 (Storage)
1. 使用 `write_to_file` 工具，將蒸餾完成的內容寫入至本地目錄：
   `C:\Users\user\.gemini\config\plugins\<skill-name>\SKILL.md`
2. 告知使用者新的 Skill 已經建立完成，並附上檔案連結。
3. 說明這個 Skill 已經可以立即在未來的對話中被觸發與使用。
