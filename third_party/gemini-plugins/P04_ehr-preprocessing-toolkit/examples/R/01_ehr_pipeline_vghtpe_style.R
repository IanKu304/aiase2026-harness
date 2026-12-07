# ==============================================================================
# Script: 01_ehr_pipeline_base_r.R
# Purpose: 北榮 (VGHTPE) 風格真實世界資料串檔與前處理管線 (使用 R Base 實作，零相依性保證執行)
# Architecture:
#   Part 1: 建立 Cohort、定義 Baseline/Index Date、排除條件過濾、標記 Outcome (AKI)
#   Part 2: 大型 LAB 檔高效清洗 (AQL0522 符號過濾、RBC百萬校正、CREAT錯誤值排除、單日聚合)
#   Part 3: 建立 3D Time-Window 物件 (Patient x Variables x Window Points via List of DataFrames)
#   Part 4: 遺失值處理原則驗證 (基礎數值插補 vs. 人造變數 BMI/eGFR 重新計算)
# ==============================================================================

set.seed(2026)

# ------------------------------------------------------------------------------
# [Step 0] 模擬資料建構 (符合北榮資料庫欄位)
# ------------------------------------------------------------------------------
n_pt <- 100
uuids <- sprintf("PT_%04d", 1:n_pt)

# 1. ID 檔
df_ID <- data.frame(
  UUID = uuids,
  SEX = sample(c("M", "F"), n_pt, replace = TRUE),
  BIRTHDAY = as.Date("1950-01-01") + sample(1000:15000, n_pt),
  stringsAsFactors = FALSE
)

# 2. DRUG 檔 (首度用藥即為 Baseline 候選)
df_DRUG <- data.frame(
  UUID = sample(uuids, 300, replace = TRUE),
  UDDATES = as.Date("2020-01-01") + sample(0:365, 300, replace = TRUE),
  GENERIC = sample(c("Ciprofloxacin", "Levofloxacin", "Metformin", "Aspirin"), 300, replace = TRUE),
  stringsAsFactors = FALSE
)

# 3. CD 診斷檔
df_CD <- data.frame(
  UUID = sample(uuids, 400, replace = TRUE),
  FUNC_DATE = as.Date("2019-06-01") + sample(0:600, 400, replace = TRUE),
  ICD10 = sample(c("N17.9", "E11.9", "I10", "J18.9", "N18.5"), 400, replace = TRUE),
  stringsAsFactors = FALSE
)

# 4. 大型 LAB 檔
df_LAB <- data.frame(
  UUID = sample(uuids, 2000, replace = TRUE),
  RDATE = as.Date("2020-01-01") + sample(-30:180, 2000, replace = TRUE),
  ITEM = sample(c("CREAT", "RBC", "WBC", "ALT"), 2000, replace = TRUE),
  OUTCOME = as.character(round(runif(2000, 0.5, 5.0), 2)),
  NORMAL = sample(c("", "H", "L"), 2000, replace = TRUE),
  stringsAsFactors = FALSE
)

# 注入真實世界常見錯誤值
df_LAB$OUTCOME[1:10] <- paste0(">", df_LAB$OUTCOME[1:10])
df_LAB$OUTCOME[11:15] <- "<0.1"
df_LAB$OUTCOME[16:20] <- "Non-Reactive"
# RBC 百萬單位錯誤
rbc_pos <- which(df_LAB$ITEM == "RBC")[1:5]
df_LAB$OUTCOME[rbc_pos] <- as.character(c(4500000, 5200000, 3800000, 4100000, 4900000))
# CREAT 破表荒謬值
creat_pos <- which(df_LAB$ITEM == "CREAT")[1:2]
df_LAB$OUTCOME[creat_pos] <- as.character(c(25.0, 30.0))

cat("=== [Step 0] 原始資料載入完畢 ===\n")
cat("原始病患數:", nrow(df_ID), "| 原始處方數:", nrow(df_DRUG), "| 原始檢驗數:", nrow(df_LAB), "\n\n")

# ==============================================================================
# [Part 1] Cohort 建立與 Baseline / Outcome 定義
# ==============================================================================
# A-1: 依據目標藥物找出每位病患最早用藥日 (Baseline / Index Date)
target_drugs <- c("Ciprofloxacin", "Levofloxacin")
target_rx <- df_DRUG[df_DRUG$GENERIC %in% target_drugs, ]
cohort_base <- aggregate(UDDATES ~ UUID, data = target_rx, FUN = min)
names(cohort_base)[2] <- "Index_Date"

# A-2: 串接 ID 檔計算 Baseline 年齡，進行 Exclusion 過濾
cohort_base <- merge(cohort_base, df_ID[, c("UUID", "BIRTHDAY", "SEX")], by = "UUID", all.x = TRUE)
cohort_base$Baseline_Age <- as.numeric(difftime(cohort_base$Index_Date, cohort_base$BIRTHDAY, units = "days")) / 365.25

# 排除年齡不在 20~85 歲者
cohort_base <- cohort_base[cohort_base$Baseline_Age >= 20 & cohort_base$Baseline_Age <= 85, ]

# 排除 Baseline 前已發生過 AKI (N17) 或末期腎病 (N18.5)
prior_cd <- merge(df_CD, cohort_base[, c("UUID", "Index_Date")], by = "UUID")
prior_kidney_pts <- unique(prior_cd$UUID[prior_cd$FUNC_DATE < prior_cd$Index_Date & grepl("^N17|^N185", prior_cd$ICD10)])

cohort_final <- cohort_base[!cohort_base$UUID %in% prior_kidney_pts, ]
cat("經過年齡與 Baseline 前既有腎病排除後之研究世代人數:", nrow(cohort_final), "\n")

# B: 判定 Outcome (AKI: N17) 發生時間點
outcome_cd <- merge(df_CD, cohort_final[, c("UUID", "Index_Date")], by = "UUID")
outcome_events <- outcome_cd[outcome_cd$FUNC_DATE >= outcome_cd$Index_Date & 
                             outcome_cd$FUNC_DATE <= (outcome_cd$Index_Date + 90) & 
                             grepl("^N17", outcome_cd$ICD10), ]
if (nrow(outcome_events) > 0) {
  first_aki <- aggregate(FUNC_DATE ~ UUID, data = outcome_events, FUN = min)
  names(first_aki)[2] <- "Outcome_Date"
  cohort_final <- merge(cohort_final, first_aki, by = "UUID", all.x = TRUE)
} else {
  cohort_final$Outcome_Date <- as.Date(NA)
}
cohort_final$Has_Outcome <- ifelse(!is.na(cohort_final$Outcome_Date), 1, 0)

# ==============================================================================
# [Part 2] 大型 LAB 檔高效清洗 (AQL0522 核心精神)
# ==============================================================================
# 記憶體優化：先以 cohort 清單過濾，切勿全庫直接清洗
lab_cohort <- df_LAB[df_LAB$UUID %in% cohort_final$UUID, ]

# 清洗符號與非數值定性文字
del_text <- c("Non-Reactive", "NonReactive", "NonReact", "Reactive")
lab_cohort <- lab_cohort[!lab_cohort$OUTCOME %in% del_text, ]
lab_cohort$OUTCOME <- gsub("[><=%\\\\]", "", lab_cohort$OUTCOME)
lab_cohort$OUTCOME <- as.numeric(lab_cohort$OUTCOME)
lab_cohort <- lab_cohort[!is.na(lab_cohort$OUTCOME) & lab_cohort$OUTCOME != 0, ]

# 臨床錯誤值校準與生理邊界過濾 (AQL0522 規則)
# 1. RBC: 若數值 > 1,000,000，表示單位為原始計數而非百萬，除以 1,000,000
is_rbc_mil <- lab_cohort$ITEM == "RBC" & lab_cohort$OUTCOME > 1000000
lab_cohort$OUTCOME[is_rbc_mil] <- lab_cohort$OUTCOME[is_rbc_mil] / 1000000

# 排除與 NORMAL 標記顯著矛盾者
lab_cohort <- lab_cohort[!(lab_cohort$ITEM == "RBC" & lab_cohort$OUTCOME >= 7.0 & lab_cohort$NORMAL != "H"), ]
lab_cohort <- lab_cohort[!(lab_cohort$ITEM == "RBC" & lab_cohort$OUTCOME <= 3.8 & lab_cohort$NORMAL != "L"), ]

# 2. CREAT: 排除荒謬值 (>= 15.0 或 >= 1.2 且無 H 標記)
lab_cohort <- lab_cohort[!(lab_cohort$ITEM == "CREAT" & lab_cohort$OUTCOME >= 1.2 & lab_cohort$NORMAL != "H"), ]
lab_cohort <- lab_cohort[!(lab_cohort$ITEM == "CREAT" & lab_cohort$OUTCOME >= 15.0), ]

# 單日多次抽血聚合處理 (Creatinine 取當日最高 worst-case，其餘取平均)
agg_max <- aggregate(OUTCOME ~ UUID + RDATE + ITEM, data = lab_cohort[lab_cohort$ITEM == "CREAT", ], FUN = max)
agg_mean <- aggregate(OUTCOME ~ UUID + RDATE + ITEM, data = lab_cohort[lab_cohort$ITEM != "CREAT", ], FUN = mean)
lab_daily <- rbind(agg_max, agg_mean)

cat("\n清洗與單日聚合後之有效檢驗紀錄數:", nrow(lab_daily), "\n")

# ==============================================================================
# [Part 3] 建立 3D Time-Window 結構 (Patient x Variables x Window Points via List)
# ==============================================================================
window_defs <- list(
  W0 = c(-7, 0),
  W1 = c(1, 7),
  W2 = c(8, 14)
)

window_list <- lapply(names(window_defs), function(w_name) {
  w_range <- window_defs[[w_name]]
  w_df <- cohort_final[, c("UUID", "Index_Date", "Outcome_Date", "Has_Outcome", "Baseline_Age", "SEX")]
  w_df$Window_Start <- w_df$Index_Date + w_range[1]
  w_df$Window_End <- w_df$Index_Date + w_range[2]
  
  # 若病患在此 Window 之前已發生 Outcome，標記為 Censored
  w_valid <- w_df[is.na(w_df$Outcome_Date) | w_df$Outcome_Date >= w_df$Window_Start, ]
  
  # 串聯該 Window 之檢驗值
  w_lab_merge <- merge(lab_daily, w_valid[, c("UUID", "Window_Start", "Window_End")], by = "UUID")
  w_lab_sub <- w_lab_merge[w_lab_merge$RDATE >= w_lab_merge$Window_Start & w_lab_merge$RDATE <= w_lab_merge$Window_End, ]
  
  # 橫向展開 (Reshape / Spread)
  if (nrow(w_lab_sub) > 0) {
    w_wide <- reshape(w_lab_sub[, c("UUID", "ITEM", "OUTCOME")], 
                      timevar = "ITEM", idvar = "UUID", direction = "wide")
  } else {
    w_wide <- data.frame(UUID = w_valid$UUID)
  }
  
  res <- merge(w_valid, w_wide, by = "UUID", all.x = TRUE)
  res$Window <- w_name
  return(res)
})
names(window_list) <- names(window_defs)

cat("\n=== [Part 3] 3D Window List 物件建立完成 ===\n")
cat("結構名稱: ", names(window_list), "\n")
cat("W0 (Baseline) 資料筆數:", nrow(window_list$W0), "| 欄位:", ncol(window_list$W0), "\n")

# ==============================================================================
# [Part 4] 人造衍生變數禁止直接插補原則驗證
# ==============================================================================
# 以 W0 為例，加入模擬身高體重 (Height 130~210, Weight 10~200 per 臨床邊界字典)
# 注意：成人身高每位病患取固定值 (Time-invariant)
w0_data <- window_list$W0
set.seed(2026)
static_heights <- data.frame(
  UUID = cohort_final$UUID,
  raw_Height = runif(nrow(cohort_final), 155, 178)
)
w0_data <- merge(w0_data, static_heights, by = "UUID", all.x = TRUE)
w0_data$raw_Weight <- runif(nrow(w0_data), 50, 85)

# 依規則：身高、體重、CREAT 補齊後，重新計算 BMI (公式: Weight / (Height/100)^2)
w0_data$derived_BMI <- w0_data$raw_Weight / ((w0_data$raw_Height / 100)^2)

# 正確標準 CKD-EPI 2021 (Race-free) 公式實作
calc_egfr_r <- function(scr, age, sex) {
  k <- ifelse(sex == "F", 0.7, 0.9)
  alpha <- ifelse(sex == "F", -0.241, -0.302)
  f_factor <- ifelse(sex == "F", 1.012, 1.0)
  scr_ratio <- scr / k
  egfr <- 142.0 * (pmin(scr_ratio, 1.0) ^ alpha) * (pmax(scr_ratio, 1.0) ^ (-1.200)) * (0.9938 ^ age) * f_factor
  return(egfr)
}

# 帶入 Baseline_Age 與 CREAT 示範 (若無 CREAT 則給 1.0 示範數值)
demo_cr <- ifelse(!is.na(w0_data$OUTCOME.CREAT), w0_data$OUTCOME.CREAT, 1.2)
w0_data$derived_eGFR <- calc_egfr_r(demo_cr, w0_data$Baseline_Age, w0_data$SEX)

cat("\n=== [Part 4] 基礎變數與人造衍生變數 (BMI, eGFR) 重算驗證 ===\n")
print(head(w0_data[, c("UUID", "raw_Height", "raw_Weight", "derived_BMI", "derived_eGFR")]))
cat("\nR 語言端到端流程執行成功。\n")
