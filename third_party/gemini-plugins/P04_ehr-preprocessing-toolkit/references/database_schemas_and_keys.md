# 健保署與北榮/三院臨床資料庫檔案架構與串檔鍵值對照表

本文件收錄於 `ehr-preprocessing-toolkit/references/`，作為未來所有 AI Agent 進行資料庫串接之權威參照。
標註 `[verified]` 者為已與實際譯碼簿/官方文件逐欄核對無誤；標註 `[unverified]` 者為根據既往專案與公開規範推導，實際使用時需先核對該專案之資料字典。

---

## 1. 北榮 (VGHTPE) 大數據中心譯碼架構 `[verified]`

> **核對來源**：北榮大數據中心官方譯碼簿 (全數 7 個工作表欄位已於 2026/10/07 完整萃取核對)。

北榮資料庫以 `UUID`（病患加密識別碼）與 `SEQCN`（就醫流水號/CASENO）為主軸。

| 檔案名稱 | 欄位數量 | 完整欄位清單 `[name verified]` | 臨床意義與語意核對狀態 |
| :--- | :--- | :--- | :--- |
| **ID** | 10 | `UUID`, `UUPIDNO`, `SEX`, `BIRTHDAY`, `BLOODTYPE`, `ZIPCODE`, `FIRSTVISIT`, `LASTVISIT`, `ISDEAD`, `CATEGORY` | `[semantics verified]` **病患地基檔**：所有研究 Cohort 的起點。`UUID` 為全庫唯一病患編號。 |
| **CD** | 37 | `FEE_YM`, `APPL_TYPE`, `HOSP_ID`, `CASE_TYPE`, `SEQ_NO`, `CURE_ITEM_NO1~4`, `FUNC_TYPE`, `FUNC_DATE`, `TREAT_END_DATE`, `CARD_SEQ_NO`, `GAVE_KIND`, `PART_NO`, `ACODE_ICD9_1~3`, `ICD_OP_CODE`, `DRUG_DAY`, `MED_TYPE`, `DRUG_AMT`, `TREAT_AMT`, `TREAT_CODE`, `DIAG_AMT`, `DSVC_NO`, `DSVC_AMT`, `CASE_PAY_CODE`, `T_AMT`, `PART_AMT`, `T_APPL_AMT`, `TRAN_IN_HOSP_ID`, `PAT_TRAN_OUT`, `ARNSECT`, `ARNHSTOT`, `ICD_OP_CODE2`, `VARCHAR` | `[semantics verified]` **門診申報檔**：`FUNC_DATE` 為看診日。診斷碼記錄於 `ACODE_ICD9_1~3`（亦有各年份 ICD10 對照）。 |
| **OO** | 23 | `FEE_YM`, `APPL_TYPE`, `CASE_TYPE`, `SEQ_NO`, `ORDER_TYPE`, `DRUG_NO`, `DRUG_USE`, `DRUG_FRE`, `UNIT_PRICE`, `TOTAL_QTY`, `TOTAL_AMT`, `ORDER_SEQ_NO`, `REL_MODE`, `PAY_RATE`, `CURE_PATH`, `PFCATG2`, `DRUGDAYS`, `CHR_MARK`, `ARNHROUT`, `ARNHPNAM`, `ARNHIREQ`, `ARNHIPCD`, `ARDDFLAG` | `[semantics verified]` **門診醫令明細檔**：透過 `FEE_YM+APPL_TYPE+CASE_TYPE+SEQ_NO` 與 CD 串接。 |
| **DD** | 102 | `FEE_YM`, `APPL_TYPE`, `CASE_TYPE`, `SEQ_NO`, `GAVE_KIND`, `TRAC_EVEN`, `CARD_SEQ_NO`, `FUNC_TYPE`, `IN_DATE`, `OUT_DATE`, `APPL_BEG_DATE`, `APPL_END_DATE`, `E_BED_DAY`, `S_BED_DAY`, `DRG_CODE`, `EXT_CODE_1~2`, `TRAN_CODE`, `ICD9CM_CODE`, `ICD9CM_CODE_1~4`, `ICD_OP_CODE_1~4`, 各項費用, `ICD6~20`, `OPD6~20`, `TWDRG`, `OESEQNO`, `NFITDRG`, `FINKEY`, `DRGTYP`, `BPSECT`, `BGIN`, `VARCHAR` | `[semantics verified]` **住院主檔**：`IN_DATE` 為入院日，`OUT_DATE` 為出院日。含有多組主次診斷與手術碼。 |
| **DO** | 21 | `FEE_YM`, `APPL_TYPE`, `CASE_TYPE`, `SEQ_NO`, `ORDER_SEQ_NO`, `ORDER_TYPE`, `ORDER_CODE`, `PAY_RATE`, `ORDER_QTY`, `ORDER_PRICE`, `ORDER_AMT`, `EXE_S_DATE`, `EXE_E_DATE`, `DRUG_PATH`, `PFKEY`, `BXLPARNO`, `BOROPTME`, `BOROPTMB`, `BDGDOS`, `AA2`, `AA0` | `[name verified / semantics partially verified]` **住院醫令明細檔**：每日給藥與處置執行紀錄。部分欄位如 AA0/AA2 為內部特殊計費註記。 |
| **LAB** | 9 | `SEQCN`, `REQNO`, `SDATE`, `RDATE`, `PFKEY`, `OUTCOME`, `NORMAL`, `ITEM`, `VARCHAR` | `[semantics verified]` **檢驗大檔**（數百萬列）：`RDATE` 報告日為真實數值時間點；`OUTCOME` 含有文字符號須剥離清洗；`NORMAL` (H/L) 為院內參考區間標記。 |
| **DRUG** | 29 | `UDDATES`, `UDDATEE`, `TYPE`, `UDTIMES`, `UDTIMEE`, `VGHDRUGNO`, `NHINO`, `ATCCODE`, `GENERIC`, `UDNAME1`, `UDNAME2`, `UDDOSUSE`, `UDDOSUNIT`, `UDCMDOSA`, `UDCMUNIT`, `UDFREQ`, `SIGNINST`, `IRBFLAG`, `IVDUR`, `IVSPEED`, `IVVOL`, `UDROUTE`, `UDDAYS`, `EXPLANATION`, `UDNHICLA`, `UDSELF`, `UDPRICE`, `SECT`, `VARCHAR` | `[name verified / semantics partially verified]` **處方專用檔**：`UDDATES`（起始日）、`UDDATEE`（結束日）、`ATCCODE`、`GENERIC`。注意：`UDDOSUSE` (給藥頻次用法), `UDCMDOSA` (單次給藥劑量), `UDDOSUNIT` (單位) 需於使用前與該批資料之 data summary 核對對照值。 |

---

## 2. 健保署 (NHIRD) 標準資料庫檔案架構 `[unverified - 需比對各年份申請之資料規格]`

健保資料庫為臺灣全民健康保險申報資料，核心結構圍繞門診、住院、醫令與承保主檔。

| 檔案代碼 | 檔案全名 | 核心內容 | 主要分析欄位 `[unverified]` | 串檔主鍵 (Join Keys) |
| :--- | :--- | :--- | :--- | :--- |
| **ID** | 承保抽樣檔 / 歸人檔 | 病患人口學特徵、性別、出生年月日 | `ID` (或加密識別碼), `SEX`, `BIRTHDAY` | `ID` |
| **CD** | 門診處方與治療簡表 | 門診就醫主紀錄（一次就醫一列） | `FEE_YM`, `APPL_TYPE`, `HOSP_ID`, `CASE_TYPE`, `SEQ_NO`, `ID`, `FUNC_DATE`, `ICD9CM_1~3` / `ICD10CM_1~5` | `FEE_YM + APPL_TYPE + HOSP_ID + CASE_TYPE + SEQ_NO` |
| **OO** | 門診處方醫令明細檔 | 門診開立之藥品、檢查、檢驗細目 | 複合鍵同 CD, `ORDER_TYPE`, `ORDER_CODE`, `TOTAL_QTY` | 透過 CD 複合鍵串聯 |
| **DD** | 住院醫療費用清單明細檔 | 住院主紀錄（一次住院一列） | `FEE_YM`, `APPL_TYPE`, `HOSP_ID`, `CASE_TYPE`, `SEQ_NO`, `ID`, `IN_DATE`, `OUT_DATE`, `ICD_DIAG_1~5` | 同上複合鍵 |
| **DO** | 住院醫療費用醫令明細檔 | 住院每日藥品、手術處置細目 | 複合鍵同 DD, `ORDER_CODE`, `ORDER_QTY`, `EXE_S_DATE` | 透過 DD 複合鍵串聯 |
| **DRUG** | 藥品特徵字典檔 | 藥品代碼對應成分名、ATC Code | `DRUG_NO`, `ATC_CODE`, `GENERIC_NAME` | `DRUG_NO` |
| **DEATH** | 死亡登記檔 | 確切死亡日期與死因 | `ID`, `D_DATE`, `D_CAUSE` | `ID` |
| **CANCER (TCDB)** | 癌症登記檔 | 確診部位、組織型態、期別 | `ID`, `DIAG_DATE`, `ICD_O_3_SITE`, `TNM_STAGE` | `ID` |

---

## 3. 三院臨床資料庫 (TMUH 附醫 / WFH 萬芳 / SHH 雙和) `[unverified - 需比對各院CRIS/EDW規格]`

三院體系在資料庫命名上常以後綴表示院區（`_t`: 附醫, `_w`: 萬芳, `_s`: 雙和）。近期資料結構 TMUH 與 SHH 極為相近。

| 檔案前綴 | 檔案說明 | 常用欄位 `[unverified]` | 串檔注意項 |
| :--- | :--- | :--- | :--- |
| **`v_chr_basic`** | 病患基本資料檔 | `CHR_NO` (病歷號), `ID_NO` (身分證加密), `BIRTH_DT`, `SEX` | 跨院合併時，同一病患在三家醫院的 `CHR_NO` 可能不同，必須依 `ID_NO` 進行跨院歸人 (Cross-hospital linking)。 |
| **`v_ipd_basic`** | 住院歷程檔 | `CHR_NO`, `IPD_NO` (住院號), `IN_DT`, `OUT_DT`, `VS_DR`, `DEPT_NO` | 一次住院對應一個 `IPD_NO`。 |
| **`v_opd_basic`** | 門診歷程檔 | `CHR_NO`, `OPD_DT`, `DEPT_NO`, `MAIN_DIAG` | 門診看診日為 `OPD_DT`。 |
| **`lab_s / lab_w / lab_t`** | 檢驗檔 | `CHR_NO`, `ORDER_DATE`, `REPORT_DATE`, `ITEM_CODE`, `RESULT_VAL`, `NORMAL_RANGE` | 各院 `ITEM_CODE` 可能有些微差異，宜透過院內檢驗對照表對齊。 |
| **`ud_s / ud_w / ud_t`** | 住院單一劑量藥物檔 | `CHR_NO`, `IPD_NO`, `DRUG_CODE`, `START_DT`, `END_DT`, `DOSE`, `FREQ` | 住院給藥紀錄，適合計算連續每日累積劑量與 IV/PO 轉換。 |

---

## 4. 大檔串聯記憶體優化守則 (幾百萬列處理技巧)

1. **先過濾、後串檔 (Filter Early, Join Late)**：
   - 絕對不可拿千萬列的 `LAB` 或 `DRUG` 直接與整個母體 Left Join。
   - 正確做法：先取得「研究納入之病患清單 (`UUID` 或 `CHR_NO`)」與「各病患的追蹤時間視窗 (`[Index - Lookback, Index + Followup]`)」，將大檔依 ID 清單與時間區間進行前置過濾，體積通常能縮減 80%~95% 以上。
2. **避免 R / Python 深度多重迴圈**：
   - **R**: 善用 `split()` 搭配 `parallel::mclapply()` 或 `future_lapply()`，或使用 `data.table` 的原生鍵值查詢 (keyed join / binary search)。
   - **Python**: 使用 `chunksize` 串流分批讀取大型 CSV/SAS 檔案，利用向量化操作 (`groupby.agg`) 避免 `iterrows`。
3. **單日多次檢驗聚合**：在橫向展開 (`spread` / `pivot`) 之前，必須在縱向狀態下依 `(ID, Date, ITEM)` 完成聚合，否則會觸發重複鍵值錯誤或記憶體耗盡。
