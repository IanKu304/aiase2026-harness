# 🎨 圖表呈現樣式庫 (Visual Style Gallery)

> **靈活選擇，不拘泥傳統**：流程圖不一定要硬性套用傳統 ANSI/ISO 規範（如圓柱體資料庫、壓扁的菱形判斷、平行四邊形 I/O）。應視受眾與場景挑選最直觀、最易讀的呈現風格。

---

## 1. 樣式 A：現代卡片風 (Modern Card & Editorial Style · 推薦首選)
* **特點**：
  - 均勻的圓角卡片 (`rx=8~12px`)，版面整齊、空間利用率最高。
  - **雙層資訊結構**：上半部動作主標籤加粗，下半部淡色標註資料產物或執行角色。
  - **靈活閘門**：不強求菱形！審核與決策點可直接使用暖沙色卡片（如 `Gate: 人工確認`）或標籤徽章呈現，避免菱形擠壓長文字。
* **最佳場景**：給主管/客戶討論、SOP 流程、文獻研讀管線、現代軟體產品文件。

---

## 2. 樣式 B：傳統標準工程風 (Standard ISO / ANSI Flowchart)
* **特點**：
  - 嚴格遵守傳統符號體系：
    - 菱形 (Diamond)：`{條件判斷}`
    - 圓柱體 (Cylinder)：`[(資料庫 / 存儲)]`
    - 平行四邊形 (Parallelogram)：`[/資料輸入輸出/]`
    - 跑道圓角 (Pill)：`([開始 / 結束])`
    - 直角矩形 (Rectangle)：`[單一處理步驟]`
* **最佳場景**：傳統製造業 SOP、ISO 認證文檔、基礎演算法教學、經典資工規格。

---

## 3. 樣式 C：極簡輕量文字流 (Minimalist Flow & Badges)
* **特點**：
  - 去除厚重色塊，僅使用精簡線框與序號徽章 (`[Step 1] ➔ [Step 2]`)。
  - 佔用空間最小，留白降到極限。
* **最佳場景**：GitHub README、終端機文字紀錄、小型腳本執行日誌 (Worklog)。

---

## 4. 樣式 D：責任邊界泳道圖 (Swimlanes & Architectural Clusters)
* **特點**：
  - 使用 Subgraphs 劃分不同的責任領域（如 `Frontend`、`Backend API`、`Database`、`Third-party Service`）。
  - 清晰展示資料如何跨越信任邊界與網路層。
* **最佳場景**：微服務互動、多 Agent 協同架構 (Multi-Agent Delegation)、跨部門審核流。
