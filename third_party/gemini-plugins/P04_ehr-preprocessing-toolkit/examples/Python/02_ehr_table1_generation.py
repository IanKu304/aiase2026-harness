"""
==============================================================================
Script: 02_ehr_table1_generation.py
Purpose: 端到端示範如何利用清洗後之 EHR 資料，產出符合國際醫學期刊規格之 Table 1
Toolkit: P04_ehr-preprocessing-toolkit
Skill: ehr-table1-patient-characteristics

Key Steps:
  1. 載入多院區住院病患與檢驗資料
  2. 依研究條件嚴格篩選（如急性肺炎住院天數 <= 10 天）
  3. 實施 Admission Day 0 Strict 基準期檢驗判定（Day >= 1 視為 Missing）
  4. 執行雙軌統計檢定（t-test / Wilcoxon, Chi-square / Fisher's exact）
  5. 匯出純淨單頁 Table 1 HTML、PDF（無跳頁）、高解析度圖表與多工作表 Excel
==============================================================================
"""

import os
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

print("Step 1: EHR Table 1 Example Pipeline initialized.")
print("To run full production pipeline, refer to:")
print("skills/ehr-table1-patient-characteristics/scripts/generate_table1_pipeline.py")
