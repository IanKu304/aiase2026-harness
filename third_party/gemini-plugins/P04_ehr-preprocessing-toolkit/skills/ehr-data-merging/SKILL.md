---
name: ehr-data-merging
description: 當需要整合門診/住院主檔、檢驗檔、用藥檔、定義 Index Date、合併處方區間，或處理單日多次重複檢驗時使用
metadata:
  version: v1
---

# EHR Data Merging (資料串檔、時間窗對齊與單日聚合)

## Trigger (觸發情境)
- 當使用者需要將門診 (CD/opd)、住院 (DD/ipd)、醫令處方 (OO/DO/drug)、檢驗 (LAB) 跨表整合時。
- 當需要定義基準日 (Index Date / Baseline) 並劃分多個追蹤時段 (Time Windows) 時。
- 當檢驗檔出現同一病患在單日內有多筆數值需要聚合時。

## Rules & Constraints (核心原則與限制)

### 1. 病患層級切分防止資料洩漏 (Patient-Level Train/Test Split)
- **鐵律**：若資料集中一位病患具有多個時間窗口 (Window Points) 或多次就診紀錄，**必須以病患唯一識別碼 (UUID / CHR_NO) 進行群組切分 (Grouped Split)**，嚴格禁止按列 (Row-level) 隨機抽樣切分！按列隨機切分會導致同一位病患的特徵洩漏到測試集。

### 2. 時間窗口與因果對齊 (Time Window & Outcome Censoring)
- 以 Index Date 為原點，設定基準期 Lookback 與追蹤期 Follow-up。
- 若病患在某個 Window 發生預測標的 (Outcome)，**僅在該 Window 標記發生**；後續所有 Window 應標記為失聯或不再追蹤 (Censored)，嚴禁繼續向前向後無限期串聯。

### 3. 單日多次檢驗聚合策略 (Same-Day Multiple Draws)
- 單日多次抽血（如急診、ICU 頻繁監測），嚴禁任由 Join 產生一對多笛卡兒乘積。
- 在 Merge 前必須於長表狀態完成聚合：
  - **極值法 (Worst-case)**：評估急性惡化（如當日最高 CREAT、最高 WBC、最低血小板、最低血壓）。
  - **平均值法 (Daily Mean)**：評估穩定生理水平（如血糖、電解質）。

### 4. 百萬列大檔記憶體優化 (Filter Early, Join Late)
- 絕對禁止拿全院數百萬列的 LAB 或 DRUG 直接與世代 Left Join。
- 正確流程：先取得合格研究世代病患清單及其觀察時間區間，對 LAB/DRUG 做前置遮罩過濾後，再做群組運算與橫向展開 (`pivot_wider` / `unstack`)。

## Step-by-Step Procedure (標準作業流程)

1. **定義 Cohort 地基與 Index Date**：
   - 依據 Inclusion criteria（如特定藥物代碼或疾病碼），抓取每位病患最早發生日作為 `Index_Date`。
2. **排除條件過濾 (CONSORT 流水帳記錄)**：
   - 排除年齡不符者、排除在 Index Date 之前即發生預測標的或禁忌症之病患，並印出各步驟剔除人數。
3. **病患層級切分 (Grouped Split)**：
   - 依 `UUID` 切分 Train 與 Test 清單。
4. **大檔篩選與單日聚合**：
   - 過濾在研究窗期內的檢驗，依 Worst-case 或 Mean 聚合為 `(UUID, Date, ITEM)` 唯一鍵值。
5. **產生多 Window 結構**：
   - 依各 Window 起訖日串聯共變數，已發生 Outcome 者中止後續 Window。
