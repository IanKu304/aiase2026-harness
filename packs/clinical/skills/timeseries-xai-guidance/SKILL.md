---
name: timeseries-xai-guidance
description: 專家級的時間序列可解釋性 (Time Series XAI) 開發指南，涵蓋事後解釋法、特徵歸因、反事實解釋以及 TSInterpret 等主流 Python 工具庫的應用標準。
---

# Time Series Explainability (XAI) Guidance

當處理時間序列模型的「可解釋性 (Explainability)」任務時，請嚴格遵循以下從 Awesome-Time-Series-Explainability 蒸餾出的最佳實踐。

## 1. 核心策略：事後解釋 (Post-Hoc) vs 內建解釋 (Ante-Hoc)
* **事後解釋 (Post-Hoc)**：如果使用者的模型已經訓練好（如 LSTM, Transformer），請使用外部解釋器。
* **內建解釋 (Ante-Hoc)**：如果使用者正在設計「全新」的模型，並要求可解釋性，請推薦以下架構：
  * **TFT (Temporal Fusion Transformers)**：適用於多步預測 (Forecasting)。
  * **RETAIN**：基於反向時間注意力機制，常應用於醫療與序列資料。
  * **XCM / XEM**：具備可解釋性的 CNN 或 Ensemble 分類模型。

## 2. 推薦的 Python 開源工具庫 (Libraries)
在生成程式碼時，請優先使用以下主流且活躍的 XAI 工具：
* **TSInterpret** (\pip install TSInterpret\)：最全面的時間序列分類 (TSC) 解釋庫。支援特徵歸因 (Feature Attribution，如 TSInsight) 與反事實解釋 (如 TSEvo)。
* **time_interpret**：統一的模型解釋庫，支援基於微擾 (Perturbation) 的分類與回歸解釋。
* **tslens**：專為 PyTorch 深度學習時間序列模型設計的解釋工具包。
* **TimeSHAP**：專門透過序列微擾 (Sequence Perturbations) 來解釋 RNN 循環神經網路。

## 3. 根據任務選擇解釋方法
### A. 特徵歸因 (Feature Attribution / Saliency)
*適用情境：「是哪個時間點或哪個變數導致了這個預測？」*
* **LIMESegment**：基於「片段 (Segment)」而非單一時間點的 LIME 解釋，更符合現實物理意義。
* **Dynamask**：利用動態遮罩 (Dynamic Masks) 來解釋時間序列預測。
* **ShapTime / TsSHAP**：專為時間序列預測 (Forecasting) 打造的 SHAP 變體。

### B. 反事實解釋 (Counterfactual Explanations)
*適用情境：「這段波型要怎麼改變，預測結果才會從 A 變成 B？」*
* **推薦方法**：Sub-SpaCE, CELS, Glacier, TSEvo, CoMTE。
* **⚠️ 實作警告**：時間序列的反事實生成必須「保持時間連續性」。絕對不可隨機擾動單一資料點，應使用基於子序列 (Subsequence) 或 Shapelet 的反事實生成技術。

## 4. 評估與基準測試 (Benchmarking)
向使用者強調：不可盲目相信 XAI 輸出的結果。
建議引入「微擾分析 (Perturbation Analysis)」——將被解釋為「重要」的時間特徵抹除後，觀察預測準確率的下降幅度。如果是學術研究，請引導參考 **XTSC-Bench** 或 **Exathlon** 等基準測試框架。
