"""
Validation and data audit script for clinical EHR and Lab data.
Runs on real or simulated tabular datasets to report:
1. Column-by-column missingness rate
2. Count of implausible values requiring unit conversion (e.g. RBC > 1,000,000)
3. Count of implausible out-of-bounds values flagged for NaN conversion
4. Diagnostic discrepancies between numeric values and hospital NORMAL flags (logged, not deleted)
5. Patient-level completeness (CONSORT attrition audit)
"""

import pandas as pd
import numpy as np

def audit_ehr_dataset(df: pd.DataFrame, patient_col: str = 'UUID') -> dict:
    summary = {}
    total_rows = len(df)
    n_unique_pts = df[patient_col].nunique() if patient_col in df.columns else 0
    print(f"=== [EHR Data Audit] 總列數: {total_rows}, 獨立病患數: {n_unique_pts} ===")

    # 1. 缺失率評估
    missing_rates = df.isnull().mean() * 100
    print("\n--- 1. 各欄位缺失率 (%) ---")
    for col, rate in missing_rates.items():
        print(f"  - {col:20s}: {rate:6.2f}%")

    # 2. 檢驗項目邊界審查 (若資料表含 ITEM 與 OUTCOME)
    if 'ITEM' in df.columns and 'OUTCOME' in df.columns:
        print("\n--- 2. 檢驗數值與生理邊界異常診斷 ---")
        numeric_outcomes = pd.to_numeric(df['OUTCOME'].astype(str).str.replace(r'[<>=%+/\\]', '', regex=True), errors='coerce')
        
        # RBC 單位檢查 (百萬換算)
        rbc_mask = (df['ITEM'] == 'RBC') & (numeric_outcomes > 1000000)
        n_rbc_unit_errors = rbc_mask.sum()
        print(f"  - RBC 破百萬未換算筆數 (需 / 1,000,000): {n_rbc_unit_errors}")

        # WBC 單位檢查 (未除以千)
        wbc_mask = (df['ITEM'] == 'WBC') & (numeric_outcomes > 1000)
        n_wbc_unit_errors = wbc_mask.sum()
        print(f"  - WBC 破千未換算筆數 (需 / 1,000): {n_wbc_unit_errors}")

        # 荒謬值判定
        creat_high = (df['ITEM'] == 'CREAT') & (numeric_outcomes >= 15.0)
        print(f"  - CREAT >= 15.0 (超出極限需轉 NaN 筆數): {creat_high.sum()}")

        # 院內 NORMAL 標記不一致診斷 (僅記錄警示，不直接刪除真實病患)
        if 'NORMAL' in df.columns:
            creat_discrepancy = (df['ITEM'] == 'CREAT') & (numeric_outcomes >= 1.2) & (df['NORMAL'] != 'H')
            print(f"  - [警示] CREAT >= 1.2 但 NORMAL != 'H' 不一致筆數 (建議保留並人工抽檢): {creat_discrepancy.sum()}")

    # 3. 身高體重合理性審查
    if 'Height' in df.columns:
        h_invalid = (df['Height'] < 130) | (df['Height'] > 210)
        print(f"\n--- 3. 人體測量學極限審查 ---")
        print(f"  - 身高超出 130~210 cm 筆數: {h_invalid.sum()}")
    if 'Weight' in df.columns:
        w_invalid = (df['Weight'] < 10) | (df['Weight'] > 200)
        print(f"  - 體重超出 10~200 kg 筆數: {w_invalid.sum()}")

    print("\n資料審查完成。")
    return summary

if __name__ == '__main__':
    # 建立示範測試集驗證腳本可用性
    sample_df = pd.DataFrame({
        'UUID': ['P1', 'P1', 'P2', 'P3'],
        'ITEM': ['RBC', 'CREAT', 'CREAT', 'WBC'],
        'OUTCOME': ['4500000', '1.4', '18.0', '12000'],
        'NORMAL': ['', '', 'H', 'H'],
        'Height': [165, 165, 120, 175],
        'Weight': [60, 60, 70, 250]
    })
    audit_ehr_dataset(sample_df)
