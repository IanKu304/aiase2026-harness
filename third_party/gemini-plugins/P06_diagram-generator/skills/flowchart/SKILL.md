---
name: flowchart
description: Routes diagram requests to specialized tools by purpose, style, and publishing needs. Triggers when creating workflows, architectures, or academic figures.
---

# Flowchart Master Skill (流程圖總控母技能)

本技能為 Antigravity 體系圖表與流程圖的單一入口路由器，依「路由 ➔ 拆解 ➔ 交付」執行。

---

## 1. 路由矩陣 (Routing Matrix)

| Purpose (目的) | 預設工具 (Tool) | 樣式 (Style) | 格式 (Format) | 特化工具 (Specialized) |
| :--- | :--- | :--- | :--- | :--- |
| **A. 討論溝通** | `process-flow-diagram` | Modern Card | HTML+SVG | `markdown-mermaid-writing` (對話直出) |
| **B. 紀錄留存** | `markdown-mermaid-writing` | Minimalist | Mermaid (`.md`) | `drawio` (可拖拉 XML) |
| **C. 論文報告** | `tikz-figure-builder` | Standard | LaTeX (`.tex`) | `paper-neural-architect` (神經網路/張量流)<br/>`drawio-academic-skills` (雙欄/色盲安全)<br/>`scientific-visualization` (多子圖)<br/>`genoffice` (投影片排版) |

> 論文與報告標準（僅目的=C 時讀取 `references/paper-presentation-rules.md`）：全英文、規範字級、低飽和色盤、緊湊留白、單向直觀箭頭。

---

## 2. 觸發與決策規則 (Decision Rules)

### 參照讀取條件
- 目的 = C ➔ 讀取 `references/paper-presentation-rules.md`
- 神經網路/深度學習模型 ➔ 調用 `paper-neural-architect`
- 使用者要求切換風格 ➔ 讀取 `references/style-gallery.md`
- 節點 > 9 或結構複雜 ➔ 讀取 `references/diagram-brain.md`

### 運作規則
1. **目的不明**：預設 A + Mermaid 快速交付，並以一句話詢問是否轉 B/C，不先提問卡住流程。
2. **目的升級**：A→C 時重用已分析架構，僅重跑工具路由與渲染。
3. **衝突優先序**：目的 > 領域特化 > 輸出格式 > 互動需求。例：「IEEE 論文神經網路架構」➔ 優先選 `paper-neural-architect`。
4. **降級順位**：工具不可用時依序降級：Draw.io XML ➔ Mermaid ➔ 純文字徽章流。
5. **缺檔降級**：引用檔不存在時直接依本文規則執行，不報錯中斷。
6. **規模拆解**：節點 > 9 拆為「總覽圖 + 子圖」，總覽圖標註子圖連結，各子圖 ≤ 9 節點。
7. **語言規範**：A/B 跟隨使用者語言；C 一律專業英文。
8. **Token 排序**：Mermaid < 文字徽章流 < Draw.io XML < TikZ < 互動 HTML；未指定時由低成本優先。
9. **架構快取**：同一對話內架構拆解（Happy Path、Gates、產物）為共用資源，換格式不重複分析。

---

## 3. 拆解與輸出規範 (Analysis & Output)
- **結構心法**：正中 Happy Path (3~5 節點)、`if/else` 轉分支、審核轉人工 Gate、`try/except` 轉側下外軌 Loopback、節點掛載產物。
- **輸出節流**：僅輸出「圖表 + ≤2 行說明」，不重述分析過程；修改時僅輸出差異。

---

## 4. 內容自檢清單 (Checklist)
- [ ] ① 使用者提供的步驟無遺漏
- [ ] ② 每個分支皆有出口
- [ ] ③ 無孤立節點與無出口循環
- [ ] ④ 箭頭方向單一直觀（無橫衝直撞）
- [ ] ⑤ 論文模式為全英文
