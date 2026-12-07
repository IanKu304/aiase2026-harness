---
name: ehr-feature-scaling
description: 當需要準備機器學習特徵、避免高基數與有序變數被盲目 One-Hot、或進行防洩漏特徵縮放時使用
metadata:
  version: v1
---

# EHR Feature Scaling & Encoding (特徵編碼與縮放)

## Trigger (觸發情境)
- 當完成數值清洗與插補後，需要將資料編碼轉為機器學習 (XGBoost, Random Forest, NN) 或統計模型可用特徵時。
- 當面對 ICD 診斷碼、藥物 ATC 碼、檢驗 Remark (H/L) 或分期變數需要選擇適當編碼策略時。
- 當需要對極端右偏的生物標記進行防洩漏縮放時。

## Rules & Constraints (核心原則與限制)

### 1. 類別變數選擇性編碼原則 (Selective Encoding)
- **高基數類別 (High-Cardinality，如 ICD 診斷、ATC 藥物碼)**：
  - **嚴禁直接全量 One-Hot**（會引發維度災難與嚴重稀疏）。
  - **正確策略**：依臨床概念分群（取前 3 碼，或統整為 Charlson Comorbidity Index / Elixhauser 疾病群組）。
- **有序類別 (Ordinal，如癌症分期 Stage I~IV、CKD Stage 1~5、Remark H/Normal/L)**：
  - **嚴禁 One-Hot**（會丟失遞增順序資訊）。
  - **正確策略**：使用有序整數編碼（如 Remark: $L \to -1, \text{Normal} \to 0, H \to 1$）。
- **低基數無序類別 (Low-Cardinality，如性別 Sex、院區 Hospital)**：
  - 類別數 $\le 5$ 時，採用 One-Hot 或 Binary Dummy。

### 2. 特徵縮放器選擇 (RobustScaler vs. StandardScaler)
- 連續臨床檢驗值（ALT, AST, Cr, 累積劑量）常呈高度偏態。
- **優先選擇 RobustScaler**（以中位數與 IQR: 25%~75% 縮放），能防禦真實重症離群值對整體分佈的扭曲。
- **嚴格隔離 Train/Test**：
  - 縮放參數（Median 與 IQR）**必須只在 Training Set 計算**，再轉換 Validation 與 Test Set。

## Step-by-Step Procedure (標準作業流程)

1. **類別分流**：
   - 區分高基數類別、有序類別與低基數無序類別。
2. **執行選擇性編碼**：
   - 有序變數依等級映射為數值；低基數無序變數進行 `get_dummies`。
3. **依病患 ID (UUID) 進行 Grouped Train/Test Split**：
   - 確保同一病患之所有紀錄留在同一集合內。
4. **Training Set 參數擬合**：
   - 在 Training Set 上計算連續特徵的中位數與 IQR。
5. **套用 Transform**：
   - 以 Training 參數將全表或 Test Set 轉換完畢。
