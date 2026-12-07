---
name: ehr-table1-patient-characteristics
description: 當需要根據完整篩選後的 EHR 臨床數據產出符合醫學期刊發表標準的 Table 1 (Baseline Patient Characteristics)、執行三院區及預後分組統計檢定 (t-test / Wilcoxon rank-sum, Chi-square / Fisher's exact)，並產出單頁無跳頁 PDF、純淨 HTML、全景圖表與缺失率統計時使用
metadata:
  version: v1
---

# EHR Table 1 & Patient Baseline Characteristics Generator (醫學論文發表級基準特徵表生成器)

## Trigger (觸發情境)
- 當需要根據電子健康紀錄（EHR）或多院區臨床數據，建立符合國際醫學期刊（如 NEJM, Lancet, JAMA 等）發表規格之 **Table 1: Baseline Characteristics of Hospitalized Patients** 時。
- 當需要依據多個醫療中心（如 SHH 雙和醫院、WFH 萬芳醫院、TMU 北醫附醫）獨立分區並列，且針對臨床主要結局（Outcome = 0 vs Outcome = 1）分別呈現連續變數與類別變數、計算雙軌假設檢定 P 值時。
- 當需要嚴格定義與執行**入院第一天（Day 0 Strict）**之基準期時間規則，並完整計算臨床變數缺失率與抽血時程統計時。
- 當需要自動化產出**完全單純無其他雜訊混雜之獨立 Table 1**（含精確佔滿單頁 A4 橫向之無跳頁 PDF 與純淨 HTML）、發表級四聯圖（Fig 1~Fig 4）、多工作表 Excel 數據庫及全景 Jupyter Demo Notebook 時。

---

## Rules & Constraints (核心原則與限制)

### 1. 世代納入排除標準鐵律：使用最終完整篩選版 Raw Data (Final Filtered Cohort Only)
- **嚴禁使用未篩選完全之原始資料庫**：
  - 在進行 Table 1 分析前，必須再次審核研究世代的包含與排除條件（Inclusion / Exclusion Criteria）。
  - **急性肺炎住院世代核心篩選**：若研究主題為急性住院患者（Acute Inpatient Cohort），**必須落實「住院天數 $\le 10$ 天」（Hospital Stay $\le 10$ Days）**之篩選條件。
  - **排除長期慢性照護族群**：長期住院（11～50+ 天）常包含呼吸照護病房（RCW/RCC）、重症加護病房長天期插管或失能安寧照護，其基本特徵與抽血模式與急性肺炎具顯著異質性，若未剔除會產生嚴重之選擇偏差（Selection Bias）與存活偏差（Length-of-Stay Bias）。

### 2. 基準期時程判定協定：入院第一天嚴格判定 (Admission Day 0 Strict)
- **黃金標準定義**：
  - 病患 Baseline 特徵**一律僅採計入院當日（Day 0，即入院首個日曆天）**之檢驗與生理量測數據。
  - **第二天（Day 1）或之後才進行的抽血與檢查，一律嚴格判定為 Missing（遺失值）**。
- **臨床決策原由**：
  - Day 0 數據最能忠實反映病患剛抵達醫院時的原始急性病況，未受住院期間抗生素治療、輸液或醫療介入干擾。
  - 避免「住院越久的病患在第 2～5 天抽血機會越高」所導致的假性採樣偏差。
- **免除 2×2 多重矩陣窮舉**：
  - 正式製作論文 Table 1 時，**不再產出 2×2（住院天數分組 × 抽血時程分組）的交錯版本**；直接以研究定義之「最終篩選條件（如 Stay $\le 10$ 天）× 入院第一天 (Day 0 Strict)」作為單一定版。

### 3. 雙軌統計檢定與數值呈現標準 (Dual Statistical Testing Engine)
- **連續型變數 (Continuous Variables)**：
  - **常態分佈檢驗**：使用 Shapiro-Wilk 檢定或偏態係數判定分佈形態。
  - **常態分佈變數**（如 Age, SBP, DBP, Platelet 等）：
    - 檢定方法：採用雙尾獨立樣本 **Student's t-test**（若方差不齊則自動切換為 Welch's t-test）。
    - 呈現格式：`mean (SD)`，數值四捨五入至小數點後 1 位（如 `74.8 (14.2)`）。
  - **非常態偏態變數**（如嚴重偏態之 CRP, BUN, WBC 等）：
    - 檢定方法：採用無母數 **Wilcoxon rank-sum test (Mann-Whitney U test)**。
    - 呈現格式：標準為 `mean (SD)`，或依期刊規範加註 `median (IQR)`。
- **類別型變數 (Categorical Variables)**：
  - **檢定方法**：
    - 建立 $2 \times 2$ 或 $R \times C$ 列聯表（Contingency Table）。
    - 優先使用 **Pearson's Chi-square test**（含 Yates 連續性修正）。
    - 若列聯表中任一儲存格之期望值（Expected Frequency）$< 5$，則自動切換為 **Fisher's exact test**。
  - **呈現格式**：`n (%)`，百分比保留至小數點後 1 位（如 `1,250 (75.0%)`）。
- **P 值呈現與醒目標記規範**：
  - 若 $P < 0.05$：視為具統計顯著性，單元格必須套用淺紅底（`#fee2e2`）與深紅粗體字（`#b91c1c`）。
  - 若 $P < 0.001$：一律標準化顯示為 `< .001`（符合 APA 與 ICMJE 醫學論文格式）。
  - 其餘 P 值四捨五入至小數點後 3 位（如 `.024`, `.815`）。

### 4. 三院區平行對照架構 (Multi-Center Stratified Columns)
- 欄位配置必須符合大型跨院區臨床研究慣例：
  - 第一欄：**Patient Characteristics**（臨床特徵名稱，含單位與分組縮排）。
  - 第二至四欄：**Shuang Ho Hospital (SHH)**（雙和醫院）$\to$ `Outcome = 0` / `Outcome = 1` / `P-value`。
  - 第五至七欄：**Wan Fang Hospital (WFH)**（萬芳醫院）$\to$ `Outcome = 0` / `Outcome = 1` / `P-value`。
  - 第八至十欄：**Taipei Medical University Hospital (TMU)**（北醫附醫）$\to$ `Outcome = 0` / `Outcome = 1` / `P-value`。
- 表頭分為兩層：
  - **Super Header**：深藍底白字，標註醫院名稱與該院總人數（如 `Shuang Ho Hospital (SHH) (N = 1,666)`）。
  - **Sub Header**：標準藍底白字，標註各組人數（如 `Outcome = 0 (n=1,500)`、`Outcome = 1 (n=166)`、`P-value`）。

---

## Deliverables & Directory Layout (標準產出檔案結構)

產出目錄必須具備清楚的階層分工，嚴禁檔案散落：

```text
results/baseline_characteristics/
├── 00_Pure_Table1_Files/                        # 📄 【純淨 Table 1 專區】(無其他內容混雜、純粹發表級表格)
│   ├── Table1_Pure_<Cohort>_Day0_Strict.html   # 🌟 純淨獨立 HTML (乾淨簡約，直接預覽)
│   └── Table1_Pure_<Cohort>_Day0_Strict.pdf    # 🌟 純淨獨立 PDF (剛好 1 頁 A4 橫向，無跳頁)
│
├── figures/                                     # 📊 【發表級高解析度圖表庫】(300 DPI)
│   ├── fig1_first_day_vs_not.png                # 圖一：入院首日 vs 非首日抽血分佈（圓餅圖 + 三院堆疊長條圖）
│   ├── fig2_stay_duration_distribution.png      # 圖二：住院天數分佈與核密度曲線 (Stay Duration)
│   ├── fig3_first_lab_cumulative_coverage.png   # 圖三：入院後抽血時間累積涵蓋率曲線 (Cumulative Coverage)
│   └── fig4_missing_rate_comparison.png         # 圖四：各臨床檢驗變數在三院區之缺失率橫向條形圖
│
├── tables/                                      # 📑 【結構化數據輸出目錄】
│   ├── table1_<Cohort>_Day0_Strict.csv          # Table 1 完整數據矩陣
│   ├── missingness_<Cohort>_Day0_Strict.csv     # 全變數缺失率統計表 (有效數/缺失數/缺失率)
│   └── timing_statistics_<Cohort>.csv           # 首筆抽血日數分佈統計表
│
├── baseline_<Cohort>_complete.xlsx              # 📗 包含 5 個工作表之完整 Excel 資料庫
├── <Cohort>_baseline_report.html                # 📑 完整全景互動式 HTML 分析報告
├── <Cohort>_baseline_report.pdf                 # 📑 完整全景連貫無空白 PDF 報告
├── Baseline_Characteristics_Demo.ipynb          # 📓 100% 預先執行完成之 Jupyter 示範筆記本
└── README.md                                    # 📘 檔案索引、臨床架構與方法學詳細說明文件
```

---

## PDF Single-Page Rendering Best Practices (A4 橫向單頁無跳頁排版訣竅)

醫學論文 Table 1 包含約 25～30 個臨床指標、表頭與類別橫幅，總列數約 35 列。若直接以瀏覽器列印，極易發生「第一頁僅有標題，整張表格被推擠至第二頁」或「末端註腳跳至次頁」的嚴重排版瑕疵。

### 關鍵 CSS 參數調校指南：

```css
@page {
    size: A4 landscape;               /* 強制 A4 橫向 (297mm x 210mm) */
    margin: 4mm 6mm 3mm 6mm;          /* 極致邊距：留出約 203mm 可列印高度 */
}

@media print {
    body { background: #fff; padding: 0; }
    .no-print { display: none; }
    th, .p-sig { 
        -webkit-print-color-adjust: exact; 
        print-color-adjust: exact;    /* 保留表頭與顯著 P 值的背景顏色 */
    }
    /* ⚠️ 踩坑警告：嚴禁在此對 table 設定 page-break-inside: avoid; */
    /* 若高度接近邊界，Chromium 會保守地將整張 table 推到第 2 頁造成第 1 頁空白！ */
}

body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    margin: 0;
    padding: 0;
    font-size: 6.8pt;                 /* 基準字級 6.8pt */
    line-height: 1.15;
}

.table-title {
    font-size: 9.8pt;
    font-weight: 700;
    color: #0f2b48;
    margin: 0 0 1px 0;
}

.table-subtitle {
    font-size: 6.9pt;
    color: #4b5563;
    margin: 0 0 2px 0;
    font-style: italic;
}

table {
    width: 100%;
    border-collapse: collapse;
    font-size: 6.8pt;
    line-height: 1.1;
    border-top: 2px solid #0f2b48;
    border-bottom: 2px solid #0f2b48;
}

th, td {
    padding: 1.5px 3.5px;             /* 極致行高 padding：每列高度控制在 3.8mm~4.0mm */
    border-bottom: 0.5px solid #e5e7eb;
}

thead tr.super-hdr th {
    background-color: #0f2b48;
    color: #ffffff;
    font-size: 7.4pt;
    padding: 2.5px 3px;
}

thead tr.sub-hdr th {
    background-color: #2563eb;
    color: #ffffff;
    font-size: 6.8pt;
    padding: 2.0px 3px;
}

tr.sec-banner td {
    background-color: #f1f5f9;
    color: #0f2b48;
    font-weight: 700;
    font-size: 6.9pt;
    padding: 1.8px 3.5px;
}

.p-sig {
    font-weight: 700;
    color: #b91c1c;
    background-color: #fee2e2 !important;
}

.table-footnote {
    margin-top: 2px;
    font-size: 6.0pt;
    color: #4b5563;
    line-height: 1.15;
    border-top: 1px solid #cbd5e1;
    padding-top: 2px;
}
```

### PDF 自動化轉換指令 (Headless Edge / Chrome)：
```powershell
msedge --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="Table1_Pure_Stay_le10_Day0_Strict.pdf" "file:///d:/path/to/Table1_Pure_Stay_le10_Day0_Strict.html"
```

---

## Step-by-Step Execution Workflow (標準作業流程)

```mermaid
flowchart TD
    A["Raw Clinical & Lab Data"] --> B["Step 1: 世代納入排除審核<br>(落實 Stay <= 10 Days 等所有 Criteria)"]
    B --> C["Step 2: 基準期時程判定<br>(Day 0 Strict 嚴格採計，Day >= 1 視為 Missing)"]
    C --> D["Step 3: EHR 資料清洗<br>(調用 ehr-sanity-check 剝離符號與跨院校準)"]
    D --> E["Step 4: 雙軌統計檢定<br>(t-test/Wilcoxon, Chi-square/Fisher's exact)"]
    E --> F["Step 5: 缺失率評估矩陣<br>(計算各院區變數有效數與缺失率)"]
    F --> G["Step 6: 發表級圖表繪製<br>(Fig 1~4: 300 DPI 論文標準視覺化)"]
    G --> H["Step 7: 純淨單頁 Table 1 渲染<br>(CSS @page A4 Landscape 極致微調，剛好 1 頁 PDF)"]
    H --> I["Step 8: 多工作表 Excel 與 Demo Notebook 封裝"]
```

### Step 1: 世代納入排除審核
- 計算住院天數：`stay_days = (DISCHARGE_DATE - ADMISSION_DATE).days`。
- 若研究定義為急性世代，過濾 `stay_days <= 10`。
- 記錄被排除之慢性長期住院病人數。

### Step 2: 基準期時程判定 (Day 0 Strict)
- 計算檢驗日與入院日差距：`delta_days = (LAB_DATE - ADMISSION_DATE).days`。
- 僅保留 `delta_days == 0` 之紀錄；若該病患在 Day 0 未進行該項目抽血，**數值保持 `NaN`**。

### Step 3: EHR 資料清洗
- 套用 [`ehr-sanity-check`](file:///C:/Users/user/.gemini/config/plugins/P04_ehr-preprocessing-toolkit/skills/ehr-sanity-check/SKILL.md)：
  - 剝離 `<0.1`、`>100` 等非數值字串。
  - 條件式單位校準（WBC、RBC、Albumin）。
  - 身高體重對調還原與生理極限值檢核。

### Step 4: 雙軌統計檢定計算
- 遍歷 Demographic, Vital Signs, Complete Blood Count, Renal & Liver, Inflammatory, Comorbidities 各類別變數。
- 自動計算各院區 `Outcome = 0` vs `Outcome = 1` 之顯著性 P 值。

### Step 5: 純淨單頁 Table 1 與全套產出交付
- 產生純淨 HTML，利用 headless msedge 生成單頁無跳頁 PDF。
- 匯出高解析度圖表、完整 Excel、Demo Notebook 與 README。

---

## Reusable Reference Script

本技能隨附可重複執行之標準管線腳本，位於：
`scripts/generate_table1_pipeline.py`

此腳本封裝了完整之資料載入、Day 0 篩選、統計檢定、HTML 生成、PDF 轉檔與圖表繪製功能，可直接被 Python 或自動化管線調用。
