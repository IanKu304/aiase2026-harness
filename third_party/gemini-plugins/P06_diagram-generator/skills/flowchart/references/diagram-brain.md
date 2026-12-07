# 🧠 圖表認知與規劃引擎 (The Diagramming Brain)

> **核心原則：認知思維（腦）與渲染語法（手）正交解耦。**  
> 「腦」負責：拆解業務與程式碼、定義資訊層級、控制認知負荷、規劃路徑拓撲。  
> 「手」負責：輸出特定語法（Mermaid、Draw.io XML/YAML、TikZ、HTML+SVG、Matplotlib、PPTX）。  
> 兩者為 **$M \times N$** 任意正交配對關係。

---

## 一、 四大圖表心智模型 (Mental Models)

在動手寫任何代碼或語法前，大腦必須先判定當前主題屬於哪一種心智模型：

```
                      ┌── 1. 業務控制流 (Control Flow / SOP) ─── 誰在什麼時機做什麼決定
                      ├── 2. 資料轉換流 (Data Flow / ETL) ───── 數據如何進來、變形、產出
心智模型 (Brain) ─────┤
                      ├── 3. 系統拓撲圖 (Architecture / Boundary) 服務元件邊界與通訊協議
                      └── 4. 狀態生命週期 (State Machine) ───── 物件在不同事件下的狀態躍遷
```

### 1. 業務控制流 (Control Flow / SOP)
* **核心關切**：時間順序、主幹路徑 (Happy Path)、審核閘門 (Gate)、人機權責劃分。
* **拆解模式**：
  - 識別 3~6 個主要 Milestone（不可逆的階段性進展）。
  - 在 Milestone 間標註 **「責任角色 (Actor)」** 與 **「確認門檻 (Gate)」**。
  - 將錯誤與駁回設計為**回退循環線 (Loopback)** 或 **終止節點 (Exit Node)**。

### 2. 資料轉換流 (Data Flow / Pipeline / ETL)
* **核心關切**：輸入 (Input) ➔ 轉換 (Transform) ➔ 輸出產物 (Artifact) ➔ 儲存 (Storage)。
* **拆解模式**：
  - 節點聚焦在「運算行為」（如特徵萃取、清洗、推論）。
  - 連接線上**明確標註流通的資料結構與檔案格式**（如 `paper.pdf + fulltext.md`、`readout.md`、`embedding [1536]`）。
  - 標示中間快取 (Cache) 與持久化資料庫 (Lakehouse/SQL)。

### 3. 系統拓撲圖 (Architecture / Component Boundary)
* **核心關切**：服務邊界、內外部系統隔離、通訊協定 (gRPC/REST/MQ)、安全網段。
* **拆解模式**：
  - 由外而內分層：客戶端 (Client) ➔ 閘道 (API Gateway) ➔ 核心業務層 (Services) ➔ 資料持久層 (Storage)。
  - 虛線邊界容器 (Subgraphs / Boundaries) 用於區分「信任網段」、「外部第三方 API」、「非同步 Worker 群」。

### 4. 狀態生命週期 (State Machine / Lifecycle)
* **核心關切**：有限狀態 (Draft ➔ In Review ➔ Approved ➔ Published)、轉移條件 (Trigger / Guard)。
* **拆解模式**：
  - 圓角框代表狀態，箭頭代表觸發事件 (Event) 與條件約束 (Condition: `[if budget > 500]`)。

---

## 二、 程式碼與資料流的逆向拆解心法 (Code-to-Diagram Heuristics)

當面對一段複雜 Codebase、演算法或自然語言描述時，依據以下三招提煉圖表骨架：

### 第 1 招：主幹抽離法 (Happy Path Stripping)
- **原則**：先假定一切執行順利，抽出唯一的「黃金主幹 (Golden Line)」，通常只有 4~5 個步驟。
- **佈局**：主幹一律走**正中間縱向瀑布流**或**橫向傳送帶**，保持視覺流暢。

### 第 2 招：決策與閘門歸納法 (Branch & Gate Factoring)
- **程式碼對應**：
  - `if ... else ...` ➔ 決策菱形 (Decision Diamond)。
  - `assert` / 權限檢查 / 人工確認 ➔ 審核閘門 (Gate Node，沙色或醒目方框)。
  - `try ... except ...` ➔ 正常路徑向下，例外路徑向側下方拉出紅色/虛線分支。

### 第 3 招：產物與標註掛載法 (Artifact Anchoring)
- 好的流程圖不是只有方塊名稱，而是有**上下文**。
- 每個節點採用 **雙層文字結構**：
  - **第一層 (Title, Bold)**：動作名稱（例如 `3 精讀與硬性驗證`）。
  - **第二層 (Subtitle/Meta, Muted)**：輸入輸出或說明（例如 `readout.md 逐維度附加`）。
- 外部輔助工具（例如 `Genoffice`）以**側向虛線附掛 (Sidecar)** 形式連接，不打斷主流程。

---

## 三、 視覺認知防衛與節點預算 (Cognitive Budgeting)

為避免圖表變成「令人看不懂的電路板」，必須遵守以下認知工程法則：

1. **Miller 7±2 節點預算 (Node Budgeting)**：
   - 一張單一視圖中，核心運算節點嚴格控制在 **5 ~ 9 個**。
   - 若流程超過 10 個步驟，禁止全部硬塞在一張圖！應採用 **雙層階層展開**（第 1 層只看 5 大階段，第 2 層子圖展開細節）。

2. **語意色彩學 (Semantic Role Colors)**：
   - 嚴禁用隨機顏色，所有顏色必須具備機能意義：
     - **綠 / 薄荷綠 (`#e2f6ee` / `#3ea884`)**：自動執行、正常運算、Agent 自主運行。
     - **沙灰 / 暖灰 (`#eeebe3` / `#b5ada1`)**：人工確認 (Gate)、外部輔助工具、需要人類介入。
     - **紫 / 靛藍 (`#7c3aed`)**：演算法模型、核心資料庫、深度運算。
     - **玫瑰紅 / 琥珀黃 (`#fb7185` / `#fbbf24`)**：關鍵決策點、警告、外部 API、重試分支。

3. **雙排折行 (Wrap) 與循環 (Loop) 走線幾何**：
   - **橫向流程** 超過 5 步：使用「S 型」或「第二排平行」折行，轉折線使用中性灰色虛線。
   - **循環監控 (Cyclical Loopback)**：折返箭頭一律走**卡片上方**（`y = 100~120`），切勿穿越其他卡片正中間！
   - **異常退回 (Exception Path)**：退回箭頭一律走**卡片下方**，使用紅色/粉色虛線。

---

## 四、 腦 (Brain) × 手 (Hands) 正交配對矩陣

大腦規劃好結構後，依據「使用情境與受眾」無縫插拔適配的工具手：

| 思考腦袋 (Cognition / Brain) | 配對工具手 (Tooling Backend / Hand) | 最佳應用場景 |
| :--- | :--- | :--- |
| **SOP 業務流 / 審核閘門** | ➔ `process-flow-diagram` (HTML+SVG) | 傳給主管、客戶檢驗邏輯，可一鍵點擊複製高畫質圖貼到會議簡報 |
| **SOP 業務流 / 審核閘門** | ➔ `markdown-mermaid-writing` (Mermaid) | 快速記錄在 GitHub PR、README、專案 Wiki 供代碼版本控制 |
| **資料管線 / ETL / 狀態機** | ➔ `drawio` (Base YAML-first) | 團隊需要用 Draw.io 拖拉微調、匯出 300dpi 向量透明圖 |
| **演算法 / 神經網路 / 數學模型**| ➔ `tikz-figure-builder` (LaTeX TikZ) | 發表 IEEE / ACM 論文，數學變數 ($x_t, W_q$) 與內文字體完美融合 |
| **神經網路 / 模型架構 / 張量流** | ➔ `paper-neural-architect` (Draw.io/SVG/PDF) | 學術論文頂會 (CVPR/ICLR/IEEE) 模型圖，標註維度變換與單雙欄排版 |
| **多模組消融實驗 / 系統管線** | ➔ `drawio-academic-skills` | 期刊雙欄論文架構圖，符合色盲安全規範與節點預算 |
| **實驗數據 / 指標 / 多子圖拼貼** | ➔ `scientific-visualization` (Matplotlib) | 嚴格調整 8pt/9pt Arial 字級，GridSpec A/B/C/D 四圖無縫拼接 |
| **報告版面整理 / 圖文排版** | ➔ `genoffice` | 自動將多張圖表 merge 拼貼、置入 PPTX 投影片頁面或轉發 PDF |

---

## 五、 最小 End-to-End 示範 (Minimal End-to-End Example)

本範例展示「Happy Path 主幹 + 人工 Gate 閘門 + 外軌 Loopback 回退線」的標準極簡 Mermaid 實作（≤ 15 行）：

```mermaid
flowchart TD
    In([Input Data]) --> P1[Feature Extraction]
    P1 --> G{Gate: Quality OK?}
    G -- Pass --> Train[Model Training]
    G -- Reject --> Fix[Adjust Parameters]
    Fix -->|Loopback| P1
    Train --> Out([Published Model])
    classDef gate fill:#fef3c7,stroke:#d97706,stroke-width:2px;
    class G gate;
    linkStyle 4 stroke:#e11d48,stroke-dasharray: 4 4;
```

