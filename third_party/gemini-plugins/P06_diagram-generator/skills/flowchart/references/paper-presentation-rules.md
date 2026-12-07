# 📄 報告與論文圖表排版規範 (Paper & Presentation Rules)

> 當流程圖目的為 **「報告用、投影片展示、論文發表 (Nature/IEEE/ACM/ArXiv)」** 時，必須嚴格遵守本規範。

---

## 1. 語言規範 (Language)
- **預設一律使用專業英文**（術語標準化，如 `Feature Extraction`, `Verification Gate`, `Latency Benchmark`）。
- **詞性一致**：步驟一律統一名詞化（如 `Data Ingestion`）或動詞原形（如 `Ingest Data`）。

---

## 2. 印刷字級標準 (Typography Standards)

| 排版場景 | 欄寬 / 尺寸 | 節點主標籤 (Title) | 次標籤/產物 (Subtitle) | 最小極限字級 | 推薦字體 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **IEEE/ACM 雙欄 (Double Column)** | 3.5 in (88 mm) | **8 ~ 9 pt** (Bold) | **7 ~ 8 pt** (Regular) | 6 pt | Arial / Helvetica / Times |
| **單欄全版 (Single Column)** | 7.0 in (180 mm) | **9 ~ 10 pt** (Bold) | **8 pt** (Regular) | 7 pt | Computer Modern / Helvetica |
| **簡報投影 (16:9 Slides)** | 1920 × 1080 px | **16 ~ 18 pt** (Bold) | **12 ~ 14 pt** (Regular) | 10 pt | Arial / Segoe UI / Inter |

---

## 3. 空間緊湊性數值 (Compact Layout & Spacing)

- **節點內距 (Node Padding)**：`8 ~ 12 px`（約 `4 ~ 6 pt`），嚴禁空蕩大框框套小文字。
- **主流程層級間距 (Rank Separation)**：`20 ~ 30 px`（約 `10 ~ 15 pt`），留白剛好容納箭頭與短標籤。
- **同級節點間距 (Node Separation)**：`15 ~ 25 px`（約 `8 ~ 12 pt`）。
- **外邊框消除**：除非表示實質系統/網路邊界 (Subgraphs)，否則禁止套用無意義的多層外框。

---

## 4. 箭頭路徑：直觀單向性 (Strict Arrow Routing)

- **單向主軸**：統一由上而下 (`TD`) 或由左至右 (`LR`)，**嚴禁上下左右混亂折返穿梭**。
- **回退軌道 (Margin Lane)**：重試循環 (Loopback) 統一由節點側邊拉出，沿圖形最外側邊界回到上方目標節點。
- **異常終止 (Abort/Exit)**：失敗路徑直接向側下方引出至終止節點，不與正中央主幹交叉。
- **正交走線**：優先採用 90 度折線或圓角折線，避免無序斜角交叉。

---

## 5. 固定低飽和色盤 (Colorblind-Safe & Grayscale Palette)

所有節點與箭頭必須採用以下固定低飽和色盤，兼顧 Okabe-Ito 色盲安全與黑白列印灰階對比（對比度 ≥ 3:1）：

| 語意類別 (Semantic Role) | 填充色 (Fill Hex) | 邊框/線條 (Stroke Hex) | 文字色 (Text Hex) | 灰階反射率 | 視覺線條特徵 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **主幹執行 (Auto Process)** | `#E2F6EE` (Sage Mint) | `#0D9488` (Teal) | `#0F172A` | ~90% Light | 實線細框 (`1px`) |
| **人工審核 (Human Gate)** | `#FEF3C7` (Warm Amber) | `#D97706` (Deep Amber)| `#0F172A` | ~85% Light | 實線粗框 (`2px`) / 醒目卡片 |
| **核心算法/模型 (Core Model)** | `#EEF2FF` (Soft Indigo) | `#6366F1` (Indigo) | `#0F172A` | ~88% Light | 圓角雙線或厚底 |
| **例外/回退 (Loopback/Abort)**| `#FFE4E6` (Soft Rose) | `#E11D48` (Rose) | `#0F172A` | ~86% Light | 虛線箭頭 (`stroke-dasharray: 4 4`) |
| **資料產物/儲存 (Artifact)** | `#F1F5F9` (Slate Gray) | `#64748B` (Slate) | `#0F172A` | ~92% Light | 實線微邊 / 次級文字標註 |
| **背景畫布 (Canvas)** | `#FFFFFF` | N/A | N/A | 100% White | 純白無底紋 |

> **列印雙重提示原則**：狀態區分不得單依賴顏色，必須搭配標籤文字（如 `[Approved]` / `[Rejected]`）或線條虛實。
