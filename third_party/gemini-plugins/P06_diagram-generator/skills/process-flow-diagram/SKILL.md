---
name: process-flow-diagram
description: Create polished process flowcharts, workflow diagrams, decision trees, and agent pipelines as self-contained HTML+SVG files or Mermaid diagrams. Supports Claude Academy Editorial Light theme (Mint & Sand) and Cocoon-AI Slate-950 Dark theme, with built-in export to PNG, PDF, and clipboard.
---

# Process Flow Diagram Generator (Claude Skill)

Generate publication-grade, professional process flowcharts, workflow maps, and decision trees directly from natural language specifications.

Inspired by:
- **Anthropic Claude Academy**: Official *Create a process flowchart* playbook & Tufte-style visual design
- **Cocoon-AI**: *process-flow-diagram-generator* v1.1 standalone HTML+SVG architecture
- **MCP Market**: *flowchart-creator* zero-dependency portable HTML standards

---

## 🎨 Dual Visual Themes

This skill supports two distinct high-aesthetic themes:

### 1. Claude Academy Editorial Light Theme (Mint & Sand)
*Best for: Scientific papers, research runbooks, agent orchestration pipelines, whitepapers, clean enterprise documentation.*

| 元素類型 | 背景色 (Fill) | 外框 (Stroke) | 文字顏色 | 語意說明 |
| :--- | :--- | :--- | :--- | :--- |
| **自動執行 (Automated)** | `#e2f6ee` | `#3ea884` (1.5px, rx=10) | 標題 `#164e3c`, 內文 `#387762` | Agent 自主運行、程式轉換、批次處理 |
| **人類閘門 (Human Gate)** | `#eeebe3` | `#b5ada1` (1.5px, rx=10) | 標題 `#3b352b`, 內文 `#6b6357` | 人工確認、審批門檻、配額選擇 |
| **外部工具 (External Tool)** | `#f6f4ee` | `#b5ada1` (1.5px 虛線 `5,3`) | 標題 `#3b352b`, 內文 `#6b6357` | 獨立工具呼叫（例如 Genoffice、外部 API） |
| **連接箭頭 (Arrow)** | 無 | `#78716c` (1.5px) | 標示 `#78716c` | 垂直/水平導流，分流 Fork 與 Join |
| **底色 (Canvas)** | `#fdfdfc` | `#e2e0da` (圓角卡片) | `#27272a` | 極簡乾淨白底，柔和陰影與邊界 |

*參考模板：`resources/template-light.html`*

---

### 2. Cocoon-AI Slate-950 Dark Theme (JetBrains Mono)
*Best for: Developer consoles, dark mode dashboards, CI/CD pipelines, cyber/ITIL workflows.*

| Step Type | Fill (rgba) | Stroke | Indicator / Icon |
| :--- | :--- | :--- | :--- |
| **Start / End** | `rgba(8, 51, 68, 0.4)` | `#22d3ee` (cyan-400) | 藥丸造型 (Pill, rx=20) |
| **Manual Step** | `rgba(6, 78, 59, 0.4)` | `#34d399` (emerald-400) | 👤 人工操作、審查 |
| **Automated Step**| `rgba(76, 29, 149, 0.4)`| `#a78bfa` (violet-400) | ⚡ 系統處理、轉換 |
| **Integration / API**| `rgba(120, 53, 15, 0.3)`| `#fbbf24` (amber-400) | 🔗 雲端、外部服務調用 |
| **Decision** | `rgba(136, 19, 55, 0.4)`| `#fb7185` (rose-400) | 菱形 (Diamond, 45° 旋轉) |
| **Prerequisites** | `rgba(30, 41, 59, 0.2)`| `#64748b` (slate-400) | 頂端虛線背景框 |

*參考模板：`resources/template.html`*

---

## 🛠️ 產出模式與調用方式

當使用者要求建立流程圖或工作流程時，根據需求選擇輸出方式：

### 模式一：獨立互動 HTML/SVG 檔案 (推薦交付物)
產出一個無外部依賴的單一 HTML 檔案，包含：
1. **SVG 視覺圖形**：嚴格計算寬度與 viewBox，杜絕截斷。
2. **免安裝匯出工具列 (Toolbar)**：
   - 📋 **複製圖片**：一鍵將 high-DPI 渲染複製到剪貼簿（可直接貼入簡報、Slack、Notion）。
   - 🖼️ **下載 PNG**：下載高清無損 PNG 圖檔。
   - 📄 **下載 PDF**：使用 jsPDF 封裝單頁 PDF，完整保留主題色調。
3. **內建腳本安全保證**：`html2canvas@1.4.1` 與 `jspdf@2.5.2` 均鎖定官方 SRI hash，具防篡改安全性。

### 模式二：Mermaid.js 快速內嵌碼 (Chat/Artifact 即時渲染)
若要在 Markdown Artifact 或聊天中直接顯示，使用對應主題的 Mermaid 樣式類別：

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#e2f6ee', 'edgeLabelBackground':'#ffffff', 'tertiaryColor': '#eeebe3'}}}%%
flowchart TD
    classDef mint fill:#e2f6ee,stroke:#3ea884,stroke-width:1.5px,color:#164e3c,rx:10,ry:10;
    classDef gate fill:#eeebe3,stroke:#b5ada1,stroke-width:1.5px,color:#3b352b,rx:10,ry:10;
    classDef dashedNode fill:#f6f4ee,stroke:#b5ada1,stroke-width:1.5px,stroke-dasharray: 5 3,color:#3b352b,rx:10,ry:10;

    N1["<b>1 廣域搜尋與篩選</b><br/><sub style='color:#387762'>候選清單，只含 metadata</sub>"]:::mint
    G1["<b>Gate : 你從清單選篇</b><br/><sub style='color:#6b6357'>排程模式依配額自動選</sub>"]:::gate
    N2["<b>2 取得全文 (單篇)</b><br/><sub style='color:#387762'>paper.pdf + fulltext.md</sub>"]:::mint
    N3["<b>3 精讀與硬性驗證</b><br/><sub style='color:#387762'>readout.md 逐維度附加</sub>"]:::mint
    EXT["<b>Genoffice</b><br/><sub style='color:#6b6357'>同時閱讀</sub>"]:::dashedNode

    N1 --> G1
    G1 --> N2
    N2 --> N3
    N3 -.- EXT

    subgraph Fork[" "]
      direction TB
      G2["<b>4a 複現計畫</b><br/><sub style='color:#6b6357'>Gate : 你核准目標與容差</sub>"]:::gate
      SUB["<b>Antigravity 2 子 agent 執行</b><br/><sub style='color:#387762'>獨立環境，跑最小實驗</sub>"]:::mint
      REP["<b>比對與報告</b><br/><sub style='color:#387762'>對照預先凍結的數字</sub>"]:::mint
      G2 --> SUB --> REP
    end

    subgraph RefBranch[" "]
      direction TB
      N4B["<b>4b 解析參考文獻</b><br/><sub style='color:#387762'>Semantic Scholar API</sub>"]:::mint
      PRI["<b>角色標記與閱讀優先度</b><br/><sub style='color:#387762'>含後續引用前 10 筆</sub>"]:::mint
      FED["<b>回灌候選清單</b><br/><sub style='color:#387762'>回到步驟 1，不自動選篇</sub>"]:::mint
      N4B --> PRI --> FED
    end

    N3 --> G2
    N3 --> N4B
```

---

## 📐 ViewBox 與防截斷核心公式

繪製 SVG 流程圖時，必須遵守以下幾何約束以防外框截斷：

1. **容器寬度安全邊界 (+48px 準則)**：
   - 若 `viewBox="0 0 W H"`，則外層 `.container` 的 `max-width` **必須設定為 `(W + 48)px`**。
   - `svg` 的 `min-width` 必須設為 `W px`。
   - 若未加上 48px，容器的 24px padding 會擠壓 SVG，導致最右側元素與箭頭在 PNG/PDF 匯出時被裁切。

2. **步進間距 (Stride)**：
   - 橫向流動時，卡片步進間距推薦 `220px`（160px 卡片寬 + 60px 箭頭與標註寬度）。
   - 縱向流動時，卡片高度 `56px~70px`，間距垂直留白 `25px~35px`。

3. **雙排折行 (Multi-Row Wrap)**：
   - 超過 5 個主要步驟時，切換為第二排折返或由左至右第二行，使用 `#94a3b8` 虛線轉折箭頭連接。

4. **週期性監控 (Cyclical Loop-Back)**：
   - 針對持續監控循環，折返線請走卡片上方 `y = 100~120` 避開主要正向流。
   - 異常路徑（Exception Path / Reject）走卡片下方，標示紅色/玫瑰色虛線。

---

## 🚀 常用流程圖場景支援

1. **AI / Multi-Agent 排程管線** (如文獻精讀、子 Agent 並行複現、評估驗收)
2. **企業審批與 Human-in-the-Loop 閘門** (如採購審批、PRD 簽核、合規稽核)
3. **CI/CD 與程式部署流** (如 PR 發起、靜態檢查、測試門控、Canary 發布)
4. **ETL / 資料同步管道** (如排程觸發、轉換正規化、寫入倉儲、警報通知)
