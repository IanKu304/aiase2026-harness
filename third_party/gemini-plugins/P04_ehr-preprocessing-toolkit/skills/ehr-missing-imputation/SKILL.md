---
name: ehr-missing-imputation
description: 當需要評估病患/變數缺失率、執行時間序列 LOCF 插補、或避免對人造衍生變數直接插補時使用
metadata:
  version: v1
---

# EHR Missing Imputation (遺失值診斷與插補)

## Trigger (觸發情境)
- 當資料表存在大量缺失 (`NaN`)，需要評估是否排除病患或剔除高缺失變數時。
- 當需要執行病患內前向填補 (LOCF / ffill) 或群體多重插補 (MICE) 時。
- 當資料中包含身高、體重、BMI、肌酸酐、eGFR、斜率 (`XX_slope`) 等特徵時。

## Rules & Constraints (核心原則與限制)

### 1. 核心鐵律：禁止直接插補人造衍生變數 (Never Directly Impute Derived Variables)
- **絕對禁止**對以下人造/衍生變數直接進行 LOCF、MICE、Mean 或 Median 插補：
  - **BMI**（身體質量指數：應由插補後之身高與體重計算）
  - **eGFR**（腎絲球過濾率：應由插補後之肌酸酐、年齡、性別計算）
  - **XX_slope**（時間斜率變數：如 `AST_slope`, `CREAT_slope`）
  - **MAP**（平均動脈壓）
- **標準正確流程**：
  $$\text{基礎變數 (身高, 體重, Cr)} \xrightarrow{\text{清洗與基礎插補}} \text{完整基礎數值} \xrightarrow{\text{標準公式}} \text{衍生人造變數 (BMI, eGFR)}$$

### 2. 成人身高特徵的時間不變性 (Time-Invariant Height)
- 成人身高隨時間幾乎不變。多次就醫出現的高度微幅浮動多為測量誤差（或手誤）。
- **做法**：計算每位病患的**中位數**或**最後一次有效身高**，廣播至該病患的所有 Time Windows，嚴禁每個 Window 各自獨立插補導致身高劇烈跳動。

### 3. 前向填補 (LOCF) 最大有效天數與防洩漏限制
- **禁止將 Outcome 發生之後的值往前帶**（防因果倒置）。
- **禁止無期限向後帶**：設定**最大有效天數 (Max Carry Days)**。例如急重症指標（肌酸酐、電解質、血壓）最多向後帶 7 天；慢性指標最多帶 30 天。超過天數者應維持 `NaN` 進入第二段群體插補。

### 4. 缺失率評估與 CONSORT 世代流向紀錄
- **變數層級**：非專科檢驗缺失率 $>70\%$ 者建議直接剔除或轉為二元指示變數 `is_tested`。
- **病患層級**：核心檢驗全數缺失者（如 SAS `cmiss(of labs[*]) = dim(labs)`）直接排除，並必須記錄被排除之人數。

## Standard Equations (標準衍生公式)

### 1. BMI 計算
$$\text{BMI} = \frac{\text{Weight (kg)}}{(\text{Height (cm)} / 100)^2}$$

### 2. CKD-EPI 2021 腎絲球過濾率 (Race-Free eGFR)
$$\text{eGFR} = 142 \times \min\left(\frac{S_{\text{cr}}}{\kappa}, 1\right)^\alpha \times \max\left(\frac{S_{\text{cr}}}{\kappa}, 1\right)^{-1.200} \times 0.9938^{\text{Age}} \times [1.012\text{ if Female}]$$
- 女性：$\kappa = 0.7, \alpha = -0.241$
- 男性：$\kappa = 0.9, \alpha = -0.302$

## Step-by-Step Procedure (標準作業流程)

1. **病患成人身高固定化**：
   - 每位病患計算身高之中位數，填補至各個 Window。
2. **病患層級核心檢驗缺失過濾**：
   - 檢查核心檢驗（Cr, WBC, RBC, ALT, AST 等），全缺者排除並記錄於 CONSORT 報表。
3. **第一段：時間序列有界前向填補 (Bounded LOCF)**：
   - 在每位病患內排序時間，設定最大有效天數進行 `ffill`。
4. **第二段：群體層級插補 (MICE / Median)**：
   - 僅在 Training Set 擬合 (`fit`)，再轉換 Test Set。
5. **重新公式化計算人造衍生特徵**：
   - 依上述標準公式重新計算 BMI 與 CKD-EPI 2021 eGFR。
