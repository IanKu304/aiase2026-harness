---
name: paper-neural-architect
description: 專門繪製學術論文、學位論文與技術報告專用的神經網路架構圖（CNN/YOLO, Transformer, Mamba/SSM, LSTM/Cell）。橋接網路教學圖與學術出版標準的鴻溝，提供單雙欄寬度控制、學術調色盤、張量維度流標註，並產出可編輯的 Draw.io 與無損向量 SVG/PDF。
---

# Paper Neural Architect (論文級神經網路架構繪製指南)

本技能針對學術論文（會議論文、期刊、碩博士論文、技術報告、專利）的模型架構圖（Figure 1 / Overview Architecture）設計。它解決了**「網路上的架構圖過於花俏、彩度過高、尺寸比例失調，無法直接投稿至論文中」**的核心缺口。

---

## 1. 觸發情境 (Trigger)

當使用者出現以下需求時觸發：
- 想要為論文、專案報告或專利繪製神經網路模型架構圖（如 CNN、Transformer、YOLO、Mamba、LSTM、Diffusion 等）。
- 提出「把這張網路上的架構圖改造成適合放進 paper 的格式」。
- 需要符合 IEEE、ACM、Springer、Elsevier 或畢業論文規格的向量架構圖。
- 需要可編輯的 `.drawio` 檔案或出版級無損向量圖（`.svg`, `.pdf`）。

---

## 2. 核心規範與設計準則 (Paper Design Rules)

### 2.1 版面與欄寬預算 (Column-Width Budget)
論文有極為嚴格的排版格線，嚴禁產出過長、過扁或無法縮放的無效圖形：

| 版面類型 | 實體寬度 | 推薦畫布寬度 (px @96dpi) | 適用場景 |
| :--- | :---: | :---: | :--- |
| **單欄 (Single Column)** | 8.0 ~ 8.8 cm (3.3 in) | **800 ~ 950 px** | 模組微觀結構（Mamba Block, LSTM Cell, Attention Block） |
| **雙欄 (Double Column / Full)** | 16.5 ~ 18.0 cm (6.9 in) | **1600 ~ 1900 px** | 全系統流程（Backbone-Neck-Head、Encoder-Decoder 全貌） |

> **長寬比建議**：高度避免超過單頁的 1/3。推薦長寬比為 **16:9**、**4:3** 或 **2.2:1**（橫向雙欄流）。

---

### 2.2 字級階梯與字體體系 (Typography Ladder)
論文圖縮小至版面時，最常犯的錯誤是「文字縮小後糊成一團」。必須嚴格遵守以下字級階梯：

```
[Level 1: 模組大區塊 / Subsystem]  -> 10 pt ~ 11 pt (粗體，如 Backbone, Decoder)
  [Level 2: 運算層 / Operator]    -> 8.5 pt ~ 9.5 pt (一般，如 Multi-Head Attention, Conv 3x3)
    [Level 3: 張量維度 / 公式]     -> 7.5 pt ~ 8.5 pt (等寬或斜體，如 H x W x C, Stride=2)
      [Level 4: 最小安全字級]     -> 嚴禁小於 6.5 pt！小於此尺寸在 PDF/列印時將無法辨識。
```
* **推薦字體**：
  - 襯線（Serif，配 Times 論文）：`Times New Roman`, `ptm`, `Nimbus Roman`
  - 非襯線（Sans-serif，現代清晰風格）：`Helvetica`, `Arial`, `Inter`
  - 數學與維度：LaTeX 格式（如 $B \times L \times D$）或等寬字體（`JetBrains Mono`）

---

### 2.3 學術印刷安全調色盤 (Academic Palette)
嚴禁使用高彩度、高飽和的霓虹色。一律使用清爽、低飽和度的「學術粉彩」或「Okabe-Ito 色盲安全色」：

| 模組功能 | 推薦填色 (Fill) | 推薦邊框 (Stroke) | 語意範例 |
| :--- | :---: | :---: | :--- |
| **卷積 / 提取特徵** | `#E0F2FE` (淡青藍) | `#0284C7` | Conv, Stem, Patch Embedding |
| **注意力 / 核心機制** | `#DBEAFE` (淡天藍) | `#2563EB` | Multi-Head Attention, Cross-Attention |
| **前饋層 / MLP** | `#FEF3C7` (淡琥珀黃) | `#D97706` | Feed-Forward Network, Linear Projection |
| **正規化 / 池化** | `#D1FAE5` (淡翠綠) | `#059669` | LayerNorm, BatchNorm, MaxPool |
| **特殊門控 / 遮罩** | `#FCE7F3` (淡玫瑰粉) | `#DB2777` | Masked Attention, Forget Gate |
| **輸入 / 輸出 / 預測** | `#F3F4F6` (高雅淡灰) | `#4B5563` | Input Tokens, Prediction, Loss |

> **列印灰階保護原則**：圖形內部的連線樣式（實線、虛線）、幾何形狀（方形、圓角矩形、圓形）必須具備獨立語意，不能「只靠顏色」區分含意。

---

## 3. 四大經典神經網路架構模式 (The 4 Archetypes)

### 模式 A：Backbone-Neck-Head (CNN / 檢測 / 分割系統)
- **視覺特徵**：
  1. 3D 特徵圖立方體（Isometric Cubes），標示空間維度縮小與通道數加倍（$H \times W \times C \to \frac{H}{2} \times \frac{W}{2} \times 2C$）。
  2. 多尺度特徵融合（FPN 自頂向下、PAN 自底向上，以跨層曲線或虛線箭頭連接）。
  3. 解耦預測頭（Decoupled Classification & Regression Heads）。

### 模式 B：Encoder-Decoder & Attention (Transformer, ViT, DiT)
- **視覺特徵**：
  1. 垂直堆疊的重複單元（以清晰的背景容器與 `Nx Layers` 標籤分組）。
  2. 嚴格的正交跳躍線（Residual Connections），直角繞開模組並在加法節點（$\oplus$）匯流。
  3. 清楚區分 Self-Attention（單一輸入分裂為 Q, K, V）與 Cross-Attention（K, V 來自 Encoder，Q 來自 Decoder）。

### 模式 C：Modern Gated & State-Space Models (Mamba, RWKV)
- **視覺特徵**：
  1. 離散 Token 矩陣塊（分段彩色長條表示特徵維度）。
  2. 梯形擴展/收縮投影（Fan-in / Fan-out Trapezoids），標註 `projection`。
  3. 雙路門控分支（Conv1D + SSM 與 殘差 SiLU），於圓形乘法節點（$\otimes$）匯流。

### 模式 D：Micro-cell & Recurrent Nodes (LSTM, GRU)
- **視覺特徵**：
  1. 水平輸送帶貫穿線（Cell State $C_t$ 頂線、Hidden State $h_t$ 底線）。
  2. 垂直輸入 $X_t$ 上衝至各門控（Forget, Input, Output）。
  3. 圓形算子（$\otimes, \oplus$）與激活函數方塊（$\sigma, \tanh$）。

---

## 4. 標準作業流程 (Step-by-Step Procedure)

### 步驟 1：架構分類與尺寸定界
1. 確認模型架構類型（模式 A / B / C / D 或混合型）。
2. 確認論文版面：
   - 局部模組圖 $\to$ 單欄規格（寬 800 ~ 950 px）。
   - 全系統全貌圖 $\to$ 雙欄規格（寬 1600 ~ 1900 px）。

### 步驟 2：撰寫宣告式 YAML 規格
使用本環境內建的 `drawio` 語法規範編寫 YAML 檔案。關鍵要素：
```yaml
meta:
  profile: academic-paper
  figureType: architecture
  theme: academic-color
  palette: okabe-ito
  title: "Model Architecture Overview"
  description: "Camera-ready vector architecture for manuscript submission."
  legend: "Boxes are operations. Cubes are 3D feature tensors. Circled ops denote pointwise arithmetic."
```

### 步驟 3：編譯與雙軌導出
執行 Draw.io CLI 進行轉譯：
```bash
# 生成可編輯 draw.io 檔案
node "C:\Users\user\.gemini\.agents\skills\drawio\scripts\cli.js" model_arch.yaml model_arch.drawio --theme academic

# 生成出版級向量 SVG 檔案
node "C:\Users\user\.gemini\.agents\skills\drawio\scripts\cli.js" model_arch.yaml model_arch.svg --theme academic
```

### 步驟 4：學術驗收門控 (Paper Gate Checklist)
在交付給使用者前，執行以下自我檢查：
- [ ] **無重疊檢查**：文字未壓在連接線上，文字方塊未超出容器邊界。
- [ ] **字級可讀性**：所有文字在 100% 比例下均能清晰閱讀，無過小字元。
- [ ] **向量無損性**：交付物為 `.drawio` 與 `.svg`，放大到 400% 不得有鋸齒或模糊。
- [ ] **數學符號準確性**：算子採用標準符號（$\oplus$ 表加法、$\otimes$ 表點乘、$\sigma$ 表 Sigmoid）。

---

## 5. 實戰示範 (Few-shot Example)

### 範例：繪製 Transformer 雙分支架構圖
**User:** 「請幫我畫一個可以放進論文的 Transformer Encoder-Decoder 架構圖。」
**Agent 思考與執行路徑：**
1. 識別為 **模式 B (Encoder-Decoder)**，設定為雙欄寬度。
2. 配置學術調色盤：黃色 FFN (`#FEF3C7`)、藍色 Attention (`#DBEAFE`)、綠色 Norm (`#D1FAE5`)。
3. 編寫 YAML 檔案並定義正交殘差線條與 $\oplus$ 節點。
4. 調用 Draw.io CLI 轉譯出 `transformer.drawio` 與 `transformer.svg`。
5. 交付連結，並告知使用者可直接在 [diagrams.net](https://app.diagrams.net/) 進行滑鼠拖曳微調，或直接將 `.svg` 插入 LaTeX/Word。
