"""
==============================================================================
Script: 01_ehr_pipeline_full_workflow.py
Purpose: 真實世界臨床資料 (EHR) 端到端完整前處理管線 (Python 實作)
Architecture:
  Step 1: 建立 Cohort、定義 Baseline/Index Date、依 Exclusion Criteria 排除病患
  Step 2: 標記預測標的 (Outcome: 如 AKI/KDIGO)，並判定確診發生時間
  Step 3: 百萬列大檔 LAB 高效過濾 (字串符號清洗、RBC/CREAT錯誤值校準、單日多次抽血聚合)
  Step 4: 建立多時間窗口結構 (Patient x Feature x Time Window)
  Step 5: 遺失值診斷 (病患嚴重缺失過濾、變數過高缺失剔除、基礎變數插補)
  Step 6: 人造變數禁止直接插補原則實作 (在基礎變數完整後重新公式化計算 BMI/eGFR/Slope)
  Step 7: 類別選擇性編碼 (非全 One-Hot) 與防洩漏 RobustScaler
==============================================================================
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# ==============================================================================
# [Step 0] 模擬資料建構 (涵蓋真實世界臨床髒資料)
# ==============================================================================
np.random.seed(2026)

# 1. ID 檔 (病患地基檔)
n_patients = 100
patient_ids = [f"PT_{i:04d}" for i in range(1, n_patients + 1)]
df_id = pd.DataFrame({
    'UUID': patient_ids,
    'SEX': np.random.choice(['M', 'F'], n_patients),
    'BIRTHDAY': [datetime(1950, 1, 1) + timedelta(days=int(d)) for d in np.random.randint(1000, 15000, n_patients)]
})

# 2. DRUG 檔 (處方用藥)
n_drugs = 300
df_drug = pd.DataFrame({
    'UUID': np.random.choice(patient_ids, n_drugs),
    'UDDATES': [datetime(2020, 1, 1) + timedelta(days=int(d)) for d in np.random.randint(0, 365, n_drugs)],
    'GENERIC': np.random.choice(['Ciprofloxacin', 'Levofloxacin', 'Metformin', 'Aspirin'], n_drugs),
    'ATCCODE': np.random.choice(['J01MA02', 'J01MA12', 'A10BA02', 'B01AC06'], n_drugs),
    'DOSE_G': np.random.uniform(0.25, 1.5, n_drugs)
})

# 3. CD 門診 / DD 住院診斷檔
n_diags = 400
df_diag = pd.DataFrame({
    'UUID': np.random.choice(patient_ids, n_diags),
    'DIAG_DATE': [datetime(2019, 6, 1) + timedelta(days=int(d)) for d in np.random.randint(0, 600, n_diags)],
    'ICD10': np.random.choice(['N17.9', 'E11.9', 'I10', 'J18.9', 'N18.5'], n_diags) # N17=AKI, N18.5=ESRD
})

# 4. 大型 LAB 檢驗檔 (包含符號、荒謬值、單日多次抽血)
n_labs = 2500
df_lab = pd.DataFrame({
    'UUID': np.random.choice(patient_ids, n_labs),
    'RDATE': [datetime(2020, 1, 1) + timedelta(days=int(d)) for d in np.random.randint(-30, 180, n_labs)],
    'ITEM': np.random.choice(['CREAT', 'RBC', 'WBC', 'ALT', 'Height', 'Weight'], n_labs),
    'OUTCOME': [str(round(x, 2)) for x in np.random.uniform(0.5, 5.0, n_labs)],
    'NORMAL': np.random.choice(['', 'H', 'L'], n_labs)
})

# 注入真實世界常見錯誤值：
df_lab.loc[0:10, 'OUTCOME'] = '>' + df_lab.loc[0:10, 'OUTCOME']
df_lab.loc[11:20, 'OUTCOME'] = '<0.1'
df_lab.loc[21:25, 'OUTCOME'] = 'Non-Reactive'
# RBC 出現百萬未換算單位
rbc_mask = df_lab['ITEM'] == 'RBC'
df_lab.loc[df_lab[rbc_mask].index[:5], 'OUTCOME'] = ['4800000', '5200000', '3900000', '4200000', '5100000']
# CREAT 破百荒謬值
creat_mask = df_lab['ITEM'] == 'CREAT'
df_lab.loc[df_lab[creat_mask].index[:3], 'OUTCOME'] = ['25.0', '35.0', '999']

print("=== [Step 0] 原始資料載入完畢 ===")
print(f"原始病患數: {len(df_id)}, 原始處方數: {len(df_drug)}, 原始檢驗數: {len(df_lab)}")

# ==============================================================================
# [Step 1] Inclusion / Exclusion Criteria 定義 Cohort 與 Baseline
# ==============================================================================
target_drugs = ['Ciprofloxacin', 'Levofloxacin']
cohort_base = df_drug[df_drug['GENERIC'].isin(target_drugs)].groupby('UUID')['UDDATES'].min().reset_index()
cohort_base.rename(columns={'UDDATES': 'Index_Date'}, inplace=True)

# 串聯基本資料計算 Baseline 年齡
cohort_base = pd.merge(cohort_base, df_id[['UUID', 'BIRTHDAY', 'SEX']], on='UUID', how='left')
cohort_base['Baseline_Age'] = (cohort_base['Index_Date'] - cohort_base['BIRTHDAY']).dt.days / 365.25

# Exclusion 1: 年齡限制 (20 ~ 85 歲)
valid_age = (cohort_base['Baseline_Age'] >= 20) & (cohort_base['Baseline_Age'] <= 85)
cohort_filtered = cohort_base[valid_age].copy()

# Exclusion 2: Baseline 前已罹患標的疾病 (AKI) 或嚴重腎病 (N18.5)
merged_prior = pd.merge(df_diag, cohort_filtered[['UUID', 'Index_Date']], on='UUID')
prior_kidney_patients = merged_prior[
    (merged_prior['DIAG_DATE'] < merged_prior['Index_Date']) &
    (merged_prior['ICD10'].str.startswith(('N17', 'N185')))
]['UUID'].unique()

cohort_final = cohort_filtered[~cohort_filtered['UUID'].isin(prior_kidney_patients)].copy()
print(f"\n經過年齡與前置病史排除後之最終研究 Cohort 病患數: {len(cohort_final)}")

# ==============================================================================
# [Step 2] 預測標的 (Outcome) 發生時間點確認
# ==============================================================================
merged_outcome = pd.merge(df_diag, cohort_final[['UUID', 'Index_Date']], on='UUID')
followup_mask = (
    (merged_outcome['DIAG_DATE'] >= merged_outcome['Index_Date']) &
    (merged_outcome['DIAG_DATE'] <= merged_outcome['Index_Date'] + timedelta(days=90)) &
    (merged_outcome['ICD10'].str.startswith('N17'))
)
outcome_dates = merged_outcome[followup_mask].groupby('UUID')['DIAG_DATE'].min().reset_index()
outcome_dates.rename(columns={'DIAG_DATE': 'Outcome_Date'}, inplace=True)

cohort_final = pd.merge(cohort_final, outcome_dates, on='UUID', how='left')
cohort_final['Has_Outcome'] = cohort_final['Outcome_Date'].notnull().astype(int)

# ==============================================================================
# [Step 3] 百萬列大型 LAB 檔高效清洗 (AQL0522 精神)
# ==============================================================================
# 記憶體優化：先依照研究 Cohort 清單過濾，切勿直接對全院千萬列進行字串與群組運算
lab_cohort = df_lab[df_lab['UUID'].isin(cohort_final['UUID'])].copy()

# 符號與非數值過濾
text_exclusions = ['Non-Reactive', 'NonReactive', 'NonReact', 'Reactive']
lab_cohort = lab_cohort[~lab_cohort['OUTCOME'].isin(text_exclusions)].copy()
lab_cohort['OUTCOME'] = lab_cohort['OUTCOME'].astype(str).str.replace(r'[<>=%+/\\]', '', regex=True)
lab_cohort['OUTCOME'] = pd.to_numeric(lab_cohort['OUTCOME'], errors='coerce')
lab_cohort = lab_cohort.dropna(subset=['OUTCOME'])
lab_cohort = lab_cohort[lab_cohort['OUTCOME'] != 0].copy()

# 臨床錯誤值校準與極限值防禦
# 1. RBC: 若數值 > 1,000,000，表示單位為原始計數而非百萬，除以 1,000,000
rbc_err = (lab_cohort['ITEM'] == 'RBC') & (lab_cohort['OUTCOME'] > 1000000)
lab_cohort.loc[rbc_err, 'OUTCOME'] = lab_cohort.loc[rbc_err, 'OUTCOME'] / 1000000

# 排除檢驗值與院內標記顯著矛盾者 (AQL0522: RBC >= 7 且無 H 標記，或 <= 3.8 且無 L 標記)
rbc_invalid = (
    ((lab_cohort['ITEM'] == 'RBC') & (lab_cohort['OUTCOME'] >= 7.0) & (lab_cohort['NORMAL'] != 'H')) |
    ((lab_cohort['ITEM'] == 'RBC') & (lab_cohort['OUTCOME'] <= 3.8) & (lab_cohort['NORMAL'] != 'L'))
)
lab_cohort = lab_cohort[~rbc_invalid].copy()

# 2. CREAT: 排除荒謬值 (>= 15.0 或 >= 1.2 且無 H 標記)
creat_invalid = (
    ((lab_cohort['ITEM'] == 'CREAT') & (lab_cohort['OUTCOME'] >= 1.2) & (lab_cohort['NORMAL'] != 'H')) |
    ((lab_cohort['ITEM'] == 'CREAT') & (lab_cohort['OUTCOME'] >= 15.0))
)
lab_cohort = lab_cohort[~creat_invalid].copy()

# 單日多次抽血聚合處理 (Same-day multiple blood draws)
# 策略：Creatinine 取當日最高 (Worst-case)，其餘取當日平均
# 分流聚合，向量化處理效率遠高於 apply:
creat_records = lab_cohort[lab_cohort['ITEM'] == 'CREAT']
creat_daily = creat_records.groupby(['UUID', 'RDATE', 'ITEM'])['OUTCOME'].max().reset_index()

other_records = lab_cohort[lab_cohort['ITEM'] != 'CREAT']
other_daily = other_records.groupby(['UUID', 'RDATE', 'ITEM'])['OUTCOME'].mean().reset_index()

lab_daily = pd.concat([creat_daily, other_daily], ignore_index=True)
print(f"清洗與單日聚合後有效檢驗紀錄數: {len(lab_daily)}")

# ==============================================================================
# [Step 4] 建立多時間窗口結構 (Time Windows: W0=Baseline, W1=Week 1, W2=Week 2)
# ==============================================================================
window_defs = {
    'W0': (-7, 0),
    'W1': (1, 7),
    'W2': (8, 14)
}

window_frames = []
for w_name, (d_start, d_end) in window_defs.items():
    w_df = cohort_final[['UUID', 'Index_Date', 'Outcome_Date', 'Has_Outcome', 'Baseline_Age', 'SEX']].copy()
    w_df['Window_Start'] = w_df['Index_Date'] + timedelta(days=d_start)
    w_df['Window_End'] = w_df['Index_Date'] + timedelta(days=d_end)
    
    # 若病患在進入該 Window 之前已發生 Outcome，標記為 Censored / 不再追蹤
    w_df = w_df[(w_df['Outcome_Date'].isnull()) | (w_df['Outcome_Date'] >= w_df['Window_Start'])].copy()
    
    # 串聯該 Window 內的 Lab
    merged_w_lab = pd.merge(lab_daily, w_df[['UUID', 'Window_Start', 'Window_End']], on='UUID')
    in_window = (merged_w_lab['RDATE'] >= merged_w_lab['Window_Start']) & (merged_w_lab['RDATE'] <= merged_w_lab['Window_End'])
    w_lab_filtered = merged_w_lab[in_window]
    
    # Pivot 為寬表
    if not w_lab_filtered.empty:
        w_pivot = w_lab_filtered.groupby(['UUID', 'ITEM'])['OUTCOME'].mean().unstack().reset_index()
        w_pivot.columns = [f"lab_{c}" if c != 'UUID' else c for c in w_pivot.columns]
    else:
        w_pivot = pd.DataFrame({'UUID': w_df['UUID']})
        
    w_combined = pd.merge(w_df, w_pivot, on='UUID', how='left')
    w_combined['Window'] = w_name
    window_frames.append(w_combined)

df_all_windows = pd.concat(window_frames, ignore_index=True)

# 模擬補入身高體重基礎數值 (Height 130~210 cm, Weight 10~200 kg per 臨床邊界字典)
# 注意：成人身高視為不隨時間變動之特徵 (Time-invariant)，每位病患計算中位數後廣播至所有 Window！
patient_static_height = {u: np.random.uniform(155, 178) for u in df_all_windows['UUID'].unique()}
df_all_windows['raw_Height'] = df_all_windows['UUID'].map(patient_static_height)

# 體重隨時間呈微幅臨床合理隨機漫步 (Random Walk, 各 Window 波動約 +/- 0.5~1.5 kg)
base_weights = {u: np.random.uniform(55, 80) for u in df_all_windows['UUID'].unique()}
window_offsets = {'W0': 0.0, 'W1': np.random.uniform(-0.8, 1.2), 'W2': np.random.uniform(-1.5, 1.8)}

def assign_smooth_weight(row):
    bw = base_weights[row['UUID']]
    w_name = row['Window']
    # 加上隨機擾動，單一 window 內波動不超過 2 kg
    return bw + window_offsets.get(w_name, 0.0) + np.random.uniform(-0.3, 0.3)

df_all_windows['raw_Weight'] = df_all_windows.apply(assign_smooth_weight, axis=1)
# 注入部分缺失
df_all_windows.loc[np.random.choice(len(df_all_windows), 15), 'raw_Weight'] = np.nan
df_all_windows.loc[np.random.choice(len(df_all_windows), 20), 'lab_CREAT'] = np.nan

# ==============================================================================
# [Step 5 & 6] 遺失值診斷與「人造衍生變數禁止直接插補」原則
# ==============================================================================
# 1. 病患層級：核心檢驗全數缺失者排除 (輸出 CONSORT 流水帳記錄)
core_features = ['lab_CREAT', 'raw_Weight']
missing_all_core = df_all_windows[core_features].isnull().all(axis=1)
n_excluded_all_missing = missing_all_core.sum()
print(f"核心指標全數缺失排除列數: {n_excluded_all_missing}")
df_cleaned = df_all_windows[~missing_all_core].copy()

# 2. 兩段式插補 (僅對基礎數值 Height, Weight, CREAT 進行，絕不直接插補 BMI)
# A. Within-patient forward fill (嚴格限制最大有效天數，如最大 7~30 天，此處在 window 序列內示範)
df_cleaned = df_cleaned.sort_values(by=['UUID', 'Window'])
for col in ['raw_Weight', 'lab_CREAT']:
    if col in df_cleaned.columns:
        df_cleaned[col] = df_cleaned.groupby('UUID')[col].ffill()

# B. 剩餘缺失以中位數填補 (實際模型中可採用 MICE，此處演示基礎變數完整性)
df_cleaned['raw_Weight'] = df_cleaned['raw_Weight'].fillna(df_cleaned['raw_Weight'].median())
df_cleaned['lab_CREAT'] = df_cleaned['lab_CREAT'].fillna(df_cleaned['lab_CREAT'].median())

# C. 基礎變數完整後，重新由公式計算人造衍生變數 (BMI 與 CKD-EPI 2021 eGFR)
# BMI = Weight / (Height/100)^2
df_cleaned['derived_BMI'] = df_cleaned['raw_Weight'] / ((df_cleaned['raw_Height'] / 100) ** 2)

# 正確標準 CKD-EPI 2021 (Race-free) 腎絲球過濾率公式
def calc_egfr_ckd_epi_2021(row):
    scr = max(float(row['lab_CREAT']), 0.1)
    age = float(row['Baseline_Age'])
    sex = str(row['SEX']).upper()
    k = 0.7 if sex == 'F' else 0.9
    alpha = -0.241 if sex == 'F' else -0.302
    female_factor = 1.012 if sex == 'F' else 1.0
    scr_ratio = scr / k
    egfr = 142.0 * (min(scr_ratio, 1.0) ** alpha) * (max(scr_ratio, 1.0) ** (-1.200)) * (0.9938 ** age) * female_factor
    return egfr

df_cleaned['derived_eGFR'] = df_cleaned.apply(calc_egfr_ckd_epi_2021, axis=1)

print("\n=== [Step 5 & 6] 衍生變數公式重算驗證 (絕非直接插補 BMI/eGFR) ===")
print(df_cleaned[['UUID', 'Window', 'raw_Height', 'raw_Weight', 'derived_BMI', 'lab_CREAT', 'derived_eGFR']].head())

# ==============================================================================
# [Step 7] 選擇性編碼 (非全 One-Hot) 與防洩漏 RobustScaler
# ==============================================================================
# 1. 類別變數選擇性編碼：
# 性別為低基數無序變數 -> One-Hot (二元)
df_cleaned['SEX_M'] = (df_cleaned['SEX'] == 'M').astype(int)

# 2. 數值特徵使用 RobustScaler，嚴格區隔 Train / Test
# 依病患 UUID 進行群組切分，確保同一病患不跨 Train/Test
unique_uuids = df_cleaned['UUID'].unique()
np.random.shuffle(unique_uuids)
train_uuids = unique_uuids[:int(len(unique_uuids) * 0.75)]

train_mask = df_cleaned['UUID'].isin(train_uuids)
features_to_scale = ['Baseline_Age', 'derived_BMI', 'lab_CREAT', 'derived_eGFR']

# 手動計算 RobustScaler 參數 (Median 與 IQR)，避免相依性報錯並完整展示原理
q25 = df_cleaned.loc[train_mask, features_to_scale].quantile(0.25)
q50 = df_cleaned.loc[train_mask, features_to_scale].quantile(0.50) # Median
q75 = df_cleaned.loc[train_mask, features_to_scale].quantile(0.75)
iqr = q75 - q25
iqr[iqr == 0] = 1.0 # 防除以零

# 嚴格只用 Train 參數進行 Transform
scaled_cols = [f"{col}_scaled" for col in features_to_scale]
for col in features_to_scale:
    df_cleaned[f"{col}_scaled"] = (df_cleaned[col] - q50[col]) / iqr[col]

print("\n=== [Step 7] 特徵縮放成果預覽 (Train 參數套用於全表) ===")
print(df_cleaned[['UUID', 'Window', 'derived_BMI', 'derived_BMI_scaled', 'lab_CREAT', 'lab_CREAT_scaled']].head())
print("\n端到端前處理流程執行完畢，資料已可直接餵入機器學習模型。")
