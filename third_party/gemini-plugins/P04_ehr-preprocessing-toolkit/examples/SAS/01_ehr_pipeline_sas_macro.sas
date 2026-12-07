/* ==============================================================================
* Script: 01_ehr_pipeline_sas_macro.sas
* Purpose: SAS 臨床資料庫端到端前處理、大檔記憶體優化與連續區間整併
* Status: [UNTESTED / TEMPLATE ONLY] (此程式碼為語法示範模板，未在真實 SAS 授權環境中編譯執行)
* Architecture:
*   Part 1: 建立 Cohort、定義 Baseline Index Date、依年齡與既有病史排除
*   Part 2: 大型 LAB 檔高效清洗 (字串符號剥除、RBC百萬校準、CREAT邊界檢查)
*   Part 3: 單日多次抽血聚合 (PROC MEANS NWAY 彙總 Worst-case)
*   Part 4: 連續醫令/住院區間合併 (Spell Consolidation Macro)
*   Part 5: 核心檢驗全數缺失病患剔除 (cmiss 陣列批次檢查)
*   Part 6: 衍生人造變數 (BMI, eGFR) 公式重算
* ============================================================================== */

/* ------------------------------------------------------------------------------
* Part 1: Cohort 建立與 Baseline / Exclusion
* ------------------------------------------------------------------------------ */
/* 尋找標的用藥 (如 Ciprofloxacin / Levofloxacin) 之最早開立日作為 Index Date */
PROC SQL;
    CREATE TABLE cohort_baseline AS
    SELECT UUID, MIN(UDDATES) AS Index_Date FORMAT=YYMMDD10.
    FROM raw_drug
    WHERE UPCASE(GENERIC) IN ('CIPROFLOXACIN', 'LEVOFLOXACIN')
    GROUP BY UUID;
QUIT;

/* 串聯病患基本資料計算 Baseline 年齡，排除不符年齡者 (20~85歲) */
PROC SQL;
    CREATE TABLE cohort_filtered AS
    SELECT a.UUID, a.Index_Date, b.SEX, b.BIRTHDAY,
           FLOOR((a.Index_Date - b.BIRTHDAY) / 365.25) AS Baseline_Age
    FROM cohort_baseline a
    LEFT JOIN raw_id b
    ON a.UUID = b.UUID
    WHERE CALCULATED Baseline_Age >= 20 AND CALCULATED Baseline_Age <= 85;
QUIT;

/* 排除 Baseline 前發生過標的疾病 (AKI: N17) 或嚴重腎病 (N18.5) */
PROC SQL;
    CREATE TABLE cohort_final AS
    SELECT *
    FROM cohort_filtered
    WHERE UUID NOT IN (
        SELECT DISTINCT UUID
        FROM raw_cd
        WHERE FUNC_DATE < Index_Date AND (ICD10 LIKE 'N17%' OR ICD10 LIKE 'N185%')
    );
QUIT;

/* ------------------------------------------------------------------------------
* Part 2: 大型 LAB 檔高效清洗 (百萬列處理原則：先由 Cohort 篩選再運算)
* ------------------------------------------------------------------------------ */
/* 記憶體優化：先只擷取研究世代的檢驗資料 */
PROC SQL;
    CREATE TABLE lab_cohort AS
    SELECT *
    FROM raw_lab
    WHERE UUID IN (SELECT UUID FROM cohort_final);
QUIT;

/* 字串符號清洗與臨床生理極限值校準 (對照 AQL0522 規則) */
DATA lab_clean;
    SET lab_cohort;
    LENGTH clean_char $50;
    
    /* 1. 清除文字型定性描述 */
    IF OUTCOME IN ('Non-Reactive', 'NonReactive', 'NonReact', 'Reactive') THEN DELETE;
    
    /* 2. 剥除 <, >, =, %, \ 符號轉數值 */
    clean_char = COMPRESS(OUTCOME, '<>=%/\');
    num_outcome = INPUT(clean_char, ?? BEST12.);
    
    IF MISSING(num_outcome) OR num_outcome = 0 THEN DELETE;
    
    /* 3. 臨床錯誤值校準 */
    /* RBC: 數值破百萬者除以 100 萬 (單位換算未除) */
    IF ITEM = 'RBC' AND num_outcome > 1000000 THEN num_outcome = num_outcome / 1000000;
    
    /* 排除與 NORMAL 標記顯著矛盾者 */
    IF ITEM = 'RBC' AND num_outcome >= 7.0 AND NORMAL ^= 'H' THEN DELETE;
    IF ITEM = 'RBC' AND num_outcome <= 3.8 AND NORMAL ^= 'L' THEN DELETE;
    
    /* CREAT: 排除荒謬值 */
    IF ITEM = 'CREAT' AND num_outcome >= 1.2 AND NORMAL ^= 'H' THEN DELETE;
    IF ITEM = 'CREAT' AND num_outcome >= 15.0 THEN DELETE;
    
    OUTCOME_CLEAN = num_outcome;
    DROP clean_char num_outcome;
RUN;

/* ------------------------------------------------------------------------------
* Part 3: 單日多次抽血聚合處理 (Same-day worst case vs. mean)
* ------------------------------------------------------------------------------ */
/* CREAT 取當日最高值 (Worst-case) */
PROC MEANS DATA=lab_clean(WHERE=(ITEM='CREAT')) NOPRINT NWAY;
    CLASS UUID RDATE ITEM;
    VAR OUTCOME_CLEAN;
    OUTPUT OUT=daily_creat(DROP=_TYPE_ _FREQ_) MAX=OUTCOME_DAILY;
RUN;

/* 其餘常規項目取當日平均值 */
PROC MEANS DATA=lab_clean(WHERE=(ITEM^='CREAT')) NOPRINT NWAY;
    CLASS UUID RDATE ITEM;
    VAR OUTCOME_CLEAN;
    OUTPUT OUT=daily_others(DROP=_TYPE_ _FREQ_) MEAN=OUTCOME_DAILY;
RUN;

DATA lab_daily_aggregated;
    SET daily_creat daily_others;
RUN;

/* ------------------------------------------------------------------------------
* Part 4: 連續醫令/住院區間合併 (Spell Consolidation)
* ------------------------------------------------------------------------------ */
/* 若前後兩筆醫令間隔 <= 1 天，自動合併為單一連續暴露段落 */
PROC SORT DATA=raw_orders OUT=orders_sorted;
    BY UUID START_DATE END_DATE;
RUN;

DATA orders_consolidated;
    SET orders_sorted;
    BY UUID;
    RETAIN seg_start seg_end;
    FORMAT seg_start seg_end YYMMDD10.;
    
    IF FIRST.UUID THEN DO;
        seg_start = START_DATE;
        seg_end = END_DATE;
    END;
    ELSE DO;
        IF START_DATE <= (seg_end + 1) THEN DO;
            seg_end = MAX(seg_end, END_DATE); /* 區間重疊或相鄰，延長結束日 */
        END;
        ELSE DO;
            OUTPUT; /* 前一段落結束，輸出該段落 */
            seg_start = START_DATE;
            seg_end = END_DATE;
        END;
    END;
    IF LAST.UUID THEN OUTPUT;
    DROP START_DATE END_DATE;
RUN;

/* ------------------------------------------------------------------------------
* Part 5: 核心檢驗全數缺失病患剔除 (cmiss 陣列邏輯)
* ------------------------------------------------------------------------------ */
DATA cohort_with_labs;
    MERGE cohort_final(IN=a) master_wide_labs(IN=b);
    BY UUID;
    IF a;
    
    ARRAY core_labs[*] lab_CREAT lab_WBC lab_RBC lab_Hb lab_ALT lab_AST;
    /* 若所有核心檢驗全部為缺失值，則剔除該病患 */
    IF CMISS(OF core_labs[*]) = DIM(core_labs) THEN DELETE;
RUN;

/* ------------------------------------------------------------------------------
* Part 6: 人造衍生變數公式重算 (BMI 與 eGFR)
* ------------------------------------------------------------------------------ */
DATA final_analytic_dataset;
    SET cohort_with_labs;
    
    /* 身高體重合法範圍防呆過濾 (AQL0522 基準: Height 130~190, Weight 10~200) */
    IF Height < 130 OR Height > 190 THEN Height = .;
    IF Weight < 10 OR Weight > 200 THEN Weight = .;
    
    /* 必須在 Height 與 Weight 補齊或確認有效後，重新計算人造變數 BMI */
    IF NOT MISSING(Height) AND NOT MISSING(Weight) AND Height > 0 THEN DO;
        derived_BMI = Weight / ((Height / 100) ** 2);
    END;
    ELSE derived_BMI = .;
    
    /* 計算 CKD-EPI 2021 (Race-free) eGFR 標準公式 */
    IF NOT MISSING(lab_CREAT) AND NOT MISSING(Baseline_Age) AND NOT MISSING(SEX) THEN DO;
        IF UPCASE(SEX) = 'F' THEN DO;
            k = 0.7; a = -0.241; f_factor = 1.012;
        END;
        ELSE DO;
            k = 0.9; a = -0.302; f_factor = 1.0;
        END;
        scr_val = MAX(lab_CREAT, 0.1);
        scr_ratio = scr_val / k;
        derived_eGFR = 142.0 * (MIN(scr_ratio, 1.0) ** a) * (MAX(scr_ratio, 1.0) ** (-1.200)) * (0.9938 ** Baseline_Age) * f_factor;
    END;
    ELSE derived_eGFR = .;
RUN;
