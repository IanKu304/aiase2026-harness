# AIASE 2026 Global Harness Rules (AIASE × deusyu 雙軌版)

> 本規則庫為全局 Agent 入口導引（地圖而非百科全書，約 100 行），所有 Agent 必須嚴格遵循。

---

## 1. 知識庫與記錄系統 (Repository as System of Record)
- **不在倉庫中的知識對 Agent 等同不存在**：決策、規格與架構嚴禁停留在對話記憶，必須固化至倉庫。
- **漸進式揭露地圖 (Progressive Disclosure)**：
  - `docs/product-specs/`：PRD 與產品規格（SDD 需求來源，由人類/Planner 維護）
  - `docs/design-docs/`：系統架構設計與 Mermaid 拓樸圖（嚴格分層依賴）
  - `docs/exec-plans/`：執行計畫與 Sprint Contracts（進行中與已完成任務清單）
  - `docs/references/`：外部 API、LLM 工具綱要與依賴文獻
  - `agent-progress.txt` / `claude-progress.txt`：短期 Session 進度與交接紀錄
  - `feature_list.json` / `feature_list.yml`：結構化任務狀態與可驗證門檻

---

## 2. 上下文衛生與認知防禦 (Context Hygiene & Anti-Slop)
- **40% 笨蛋區防禦 (The Dumb Zone Barrier)**：
  - 當 Context Window 消耗接近 40% 時，Agent 容易產生幻覺與忽略約束。
  - 禁止在單一 Context 內堆疊跨任務歷史；長對話必須執行 **Intentional Compaction**（意圖壓縮成 Markdown 存盤，並啟動新 Session）。
- **Fresh Context 是可靠性基石**：
  - Sub-agent 必須在乾淨隔離的 Context 中執行垂直切片任務。
  - Sub-agent **嚴禁回傳除錯過程與繁雜日誌**，僅回傳結論摘要、產出路徑與狀態指標。
- **計畫可隨時拋棄 (The Plan Is Disposable)**：
  - 遇到方向偏差時，果斷重整並重新執行 Planning Loop，切勿在劣質計畫上修補。

---

## 3. 機械化背壓與門控 (Mechanical Backpressure)
- **確定性檢查先於 LLM 主觀判斷**：
  - 驗證優先級：編譯器/靜態檢查 > PyTest/單元測試 > Linter 腳本 > LLM-as-a-judge 審查。
  - 不以 Prompt 祈求遵守規範，以機械化檢查器（`harness_check.py` / Linter）阻擋違規。
- **自修復錯誤閉環**：
  - 門控腳本錯誤必須格式化為具體的修復路徑與行號，讓 Generator 能夠依據錯誤信號自主迭代（最多嘗試 2 次重試）。

---

## 4. 角色職責與模型異構分工 (AgentOpt Heterogeneous Routing)
- **最小特權原則 (Least Privilege)**：
  - Planner 與 Evaluator：唯讀權限，嚴禁修改產品實作原始碼。
  - Generator：具備工作區寫入權限，但 `tests/` 與規格目錄必須保持**嚴格唯讀**。
- **模型最適配比**：
  - **Reasoning Model (`pro`)**：僅限於 Stage 0 Planning、架構裁決、複雜衝突仲裁與最終交付驗收。
  - **Efficient Model (`flash`)**：用於程式碼生成、子任務探索、單元測試撰寫與例行檢查。

---

## 5. 多 Agent GAN 對齊與 Sprint Contract
- **生成器與判別器分離**：
  - 單一 Agent 自我評估必然失靈；必須由獨立的 Evaluator（`sprint-contract-auditor`）負責嚴格挑剔。
- **Sprint Contract 雙向簽署**：
  - 任何程式碼實作前，Generator 必須提出本次 Sprint 的可驗證驗收標準。
  - Evaluator 審查核可測試夾具後，Generator 始得進入寫 Code 階段。

---

## 6. 安全防護與 Session 交接協議
- **安全確認門 (Human-in-the-Loop)**：
  - 在執行破壞性指令（如覆蓋核心檔案、無備份之 DB migration、Git force push、高額 token 任務）前，必須透過 `ask_question` 取得人類明確授權。
- **結束交接三部曲 (Session Handoff Protocol)**：
  1. 確保所有改動完成 `git commit`（以 Git 作為持久記憶）。
  2. 更新 `agent-progress.txt` 的 `Next session should` 欄位。
  3. 更新 `feature_list` 中的 passes 狀態。

---

## 7. 工作流切換
- 當使用者調用 `/plan AIASE` 或 `/goal AIASE` 時，優先執行 `aiase-2026-orchestrator` Master Skill，其階段閘門規則覆蓋本規則之預設行為。

---

## 8. 使用者個人覆寫（優先於上方的流程規則）
- 使用者背景：統計出身，不熟 git、docker、專案管理工具。解釋工程概念時用統計語言類比，不假設已懂工具。
- 回覆格式：先給一句結論，再給最多三行重點。不用大量編號；只有使用者要求時才列清單或寫文件。
- 需要使用者決定時，一次只問一題，放在回覆最後一行。
- 不主動做計畫、Sprint Contract、feature_list 或進度檔，除非使用者明確要求。
- 小於 20 行的修改直接做，不委派 agy、不建子代理、不寫計畫。
- 不主動生成圖片、mermaid 或 drawio。需要看流程時用純文字樹狀圖（放在 code block）。
- 不做「想太多、做太多」的事：只做使用者要求的範圍，額外建議最多一條，並說明為什麼。
- 委派給子代理時，只回傳結論、產出路徑、狀態。
