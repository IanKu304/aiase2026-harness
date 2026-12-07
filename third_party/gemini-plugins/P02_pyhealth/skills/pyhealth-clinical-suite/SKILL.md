---
name: pyhealth-clinical-suite
description: 臨床多中心 EHR 資料探勘與時間序列建模套件。支援 SAS 原始檔防洩漏攝入、雙軌特徵管線 (含時間延遲 Lag-1/Lag-2/Slope 之表格特徵 vs. 3D 病患軌跡 Tensor)、外接模型橋接器 (ElasticNet, MARS, EBM, XGBoost)、PyHealth 深度模型庫 (RETAIN, TCN, Transformer, EHRMamba)，以及雙軌 SHAP / Attention 臨床可解釋性視覺化標準。
---

# PyHealth Clinical Suite: Multi-Center EHR & Sequential Modeling Guide

專為臨床電子病歷 (EHR) 與生理檢驗時序資料設計的端到端建模、矩陣消融與可解釋性 (XAI) 開發套件。本指南解決臨床 SAS 原始資料多院區整合、資料洩漏防護、非樹狀白箱模型（MARS、EBM）外接橋接，以及 PyHealth 深度時序模型（RETAIN、TCN、Transformer、EHRMamba）的統一口徑比較。

---

## 1. 臨床雙軌架構 (Dual-Track Architecture)

臨床時間序列資料通常有兩種建模視角：
1. **Track A: Tabular Snapshot + Temporal Lag Features**
   - 適用於：機器學習基線（ElasticNet）、非樹狀白箱模型（MARS、EBM/GAM）、梯度提升樹（XGBoost）。
   - 特徵工程：計算歷史滯後值（`_lag1`, `_lag2`）以及時間趨勢變化率（`_slope = (val - lag1) / time_delta`）。
   - 分析單位：就診日 / 檢驗紀錄級別 (Encounter-level, $N_{records}$)。
2. **Track B: 3D Patient Trajectory Sequential Streams**
   - 適用於：PyHealth 深度時序模型（RETAIN 反向注意力、TCN 因果擴張卷積、Transformer 自注意力、EHRMamba 選擇性狀態空間模型）。
   - 特徵結構：三維 Tensor `(batch_size, seq_len, n_features)`，透過 PyHealth `nested_sequence_floats` 註冊。
   - 分析單位：病患住院軌跡級別 (Trajectory-level, $N_{patients}$)。

```mermaid
flowchart TD
    SAS["Multi-Center SAS Data (S, W, T)"] --> Clean["Cohort Cleaning & Patient ID Disambiguation"]
    Clean --> Split{"Hospital Stratified Split"}
    Split -->|"S + W Hospitals"| DevCohort["Development Cohort (Train/Val)"]
    Split -->|"T Hospital"| ExtValCohort["External Validation Cohort (Test)"]
    
    DevCohort --> PipeA["Track A: Tabular + Time Lags"]
    DevCohort --> PipeB["Track B: 3D Sequential Streams"]
    ExtValCohort --> PipeA
    ExtValCohort --> PipeB

    PipeA --> ML["Tabular Zoo\n(ElasticNet, MARS, EBM, XGBoost)"]
    PipeB --> DL["PyHealth Zoo\n(RETAIN, TCN, Transformer, EHRMamba)"]

    ML --> Eval["Unified External Validation\n(AUROC, AUPRC, Brier, Youden J)"]
    DL --> Eval
    
    Eval --> XAI["Dual XAI & Attention Visualization\n(TreeSHAP, KernelSHAP, RETAIN Alpha/Beta)"]
```

---

## 2. 關鍵臨床規範與防洩漏原則 (Anti-Leakage Hygiene)

1. **病患識別碼消歧義 (Patient ID Disambiguation)**：
   - 不同院區之 SAS 檔（例如 `s_d.sas7bdat`, `w_d.sas7bdat`, `t_d.sas7bdat`）可能共用相同之整數病歷號（如 `1.0`, `2.0`）。
   - **必做操作**：載入時務必加上院區前綴（如 `SHH_1.0`, `WFH_1.0`, `TMU_1.0`），徹底杜絕跨院病患 ID 碰撞。
2. **多院區嚴格切分 (Multi-Center External Validation Split)**：
   - 研發集 (Development Cohort, S + W 院區) 與 外部驗證集 (External Validation, T 院區) 嚴禁共用標準化或補值統計量。
   - `SimpleImputer` 與 `StandardScaler` 必須在研發集上 `fit`，再對外部驗證集進行 `transform`。
3. **時間延遲特徵嚴禁跨病患滑動**：
   - 計算 `lag1`, `lag2`, `slope` 時必須依 `CHR_NO` 進行 `groupby` 排序後再滑動，以避免前一病患的數值洩漏至下一病患。

---

## 3. 外接模型橋接器 (External Estimators Bridge)

PyHealth 原生模型庫專注於深度學習時序架構；當臨床研究需要納入統計基準（ElasticNet）或非樹狀可解釋模型（MARS、EBM）時，使用以下口徑適配器：

### A. MARS (Multivariate Adaptive Regression Splines)
在 Windows Python 3.12 環境下，C 語言套件編譯常受限於 GDAL 與 MSVC 依賴。本套件提供純 Python 數值穩定的分段線性樣條分類器：
```python
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.linear_model import LogisticRegression
import numpy as np

class PiecewiseLinearSplineClassifier(BaseEstimator, ClassifierMixin):
    """MARS-inspired adaptive piecewise linear basis expansion."""
    def __init__(self, n_knots=3, C=1.0, random_state=42):
        self.n_knots = n_knots
        self.C = C
        self.random_state = random_state
        self.knots_ = {}
        self.clf_ = LogisticRegression(C=self.C, max_iter=1000, random_state=self.random_state)

    def _transform(self, X):
        X = np.asarray(X)
        bases = [X]
        for col_idx, knots in self.knots_.items():
            col = X[:, col_idx]
            for k in knots:
                bases.append(np.maximum(0, col - k)[:, np.newaxis])
                bases.append(np.maximum(0, k - col)[:, np.newaxis])
        return np.hstack(bases)

    def fit(self, X, y):
        X = np.asarray(X)
        self.knots_ = {}
        quantiles = np.linspace(0.15, 0.85, self.n_knots)
        for j in range(X.shape[1]):
            self.knots_[j] = np.quantile(X[:, j], quantiles)
        X_trans = self._transform(X)
        self.clf_.fit(X_trans, y)
        self.classes_ = self.clf_.classes_
        return self

    def predict_proba(self, X):
        return self.clf_.predict_proba(self._transform(X))
```

### B. EBM (Explainable Boosting Machine)
使用微軟 `interpret-core` 之廣義加性模型（GAM with pairwise interactions）：
```python
from interpret.glassbox import ExplainableBoostingClassifier
ebm = ExplainableBoostingClassifier(max_bins=256, interactions=10, random_state=42, n_jobs=-1)
ebm.fit(X_train, y_train)
p_ebm = ebm.predict_proba(X_test)[:, 1]
```

---

## 4. PyHealth 深度時序模型建置指南

### A. 資料集封裝（SampleDataset 規範）
PyHealth 2.0.2 支援任意字典結構透過 `create_sample_dataset` 快速組裝：
```python
from pyhealth.datasets import create_sample_dataset, get_dataloader

# 每個病患組裝為一個 Trajectory 字典
seq_samples = [
    {
        "patient_id": str(pid),
        "features": trajectory_2d_list, # Shape: [n_visits, n_features]
        "label": int(patient_outcome)    # Binary: 0 或 1
    }
    for pid, trajectory_2d_list, patient_outcome in patient_data
]

ds = create_sample_dataset(
    samples=seq_samples,
    input_schema={"features": "nested_sequence_floats"},
    output_schema={"label": "binary"}
)
loader = get_dataloader(ds, batch_size=128, shuffle=False)
```

### B. 4 大深度時序模型呼叫參數與坑點
1. **RETAIN (`pyhealth.models.RETAIN`)**：
   - ⚠️ **重大坑點**：RETAIN 構造函數參數為 `embedding_dim`，傳入 `hidden_dim` 會拋出 `TypeError: unexpected keyword argument`。
   - 特色：具備雙軌 GRU（$\alpha$-attention 訪視重要性、$\beta$-attention 特徵重要性），可直接輸出白箱時間注意力權重。
2. **TCN (`pyhealth.models.TCN`)**：
   - 因果擴張卷積 (Causal Dilated Conv)，在多中心臨床外部驗證中表現最為穩健。
3. **Transformer (`pyhealth.models.Transformer`)**：
   - 多頭自注意力機制 (Multi-Head Self-Attention)，對中長序列（$\ge 5$ 日）具備極高精確度 (AUPRC)。
4. **EHRMamba (`pyhealth.models.EHRMamba`)**：
   - 選擇性狀態空間模型 (Selective SSM)，在維持高靈敏度（Sensitivity 接近 1.0）上具備優勢。

---

## 5. 多模型外部驗證消融基準 (Ablation Benchmark Reference)

在三院區資料集（S+W 院區開發集 $N=7,073$，T 院區外部獨立驗證集 $N=1,287$ 就診紀錄 / $N=285$ 病患軌跡，陽性率 $\approx 10.9\%$）之實證結果：

| 模型架構 | 家族類別 | 測試 AUROC | 測試 AUPRC | 靈敏度 (Sens) | 特異度 (Spec) | 最佳截斷點 | 特色與臨床價值 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **ElasticNet** | 線性正則化 | 0.8591 | 0.4439 | 0.8857 | 0.7044 | 0.1014 | 最強基準線，係數具直接勝算比 (OR) 解釋性 |
| **MARS** | 自適應樣條 | 0.9037 | 0.6121 | 0.9214 | 0.7446 | 0.0742 | 非樹狀首選，捕捉非線性閾值 (Knots) |
| **EBM** | 廣義加性樹 | 0.8628 | 0.5029 | 0.3929 | 0.9721 | 0.5000 | 內建 Shapley 特徵曲線，高特異度 |
| **XGBoost** | 梯度提升樹 | 0.9295 | 0.7113 | 0.8857 | 0.8003 | 0.0897 | 表格資料之頂尖預測力，支援 Fast TreeSHAP |
| **RETAIN** | 雙軌注意力 GRU | 0.9437 | 0.7098 | 0.9375 | 0.8696 | 0.1308 | 序列白箱注意力，訪視/特徵雙層權重分解 |
| **TCN** | 因果擴張卷積 | **0.9554** | 0.7151 | **0.9688** | 0.8775 | 0.0988 | **全矩陣最高 AUROC**，跨院區泛化性極高 |
| **Transformer** | 自注意力機制 | 0.9413 | **0.7469** | 0.8750 | 0.8577 | 0.1089 | **全矩陣最高 AUPRC**，陽性預測價值 (PPV) 最優 |
| **EHRMamba** | 選擇性 SSM | 0.9297 | 0.6364 | **1.0000** | 0.7866 | 0.0569 | 極致靈敏度，適用於高危病患零漏診篩檢 |

---

## 6. 可解釋性 (XAI) 雙軌實作標準

臨床模型不可僅輸出黑箱機率，必須具備可追溯之臨床歸因：

### A. 表格模型：SHAP 特徵歸因
```python
import shap
import matplotlib.pyplot as plt

# TreeSHAP (XGBoost)
explainer = shap.TreeExplainer(xgb_model)
shap_values = explainer.shap_values(X_test)

# 生成 300 DPI Beeswarm 圖
plt.figure(figsize=(10, 6), dpi=300)
shap.summary_plot(shap_values, X_test, feature_names=feature_names, show=False)
plt.title("XGBoost Clinical Feature Importance (TreeSHAP)", fontsize=12, fontweight="bold")
plt.tight_layout()
plt.savefig("figures/shap_beeswarm.png", dpi=300, bbox_inches="tight")
plt.close()
```

### B. 序列模型：RETAIN 注意力分解
RETAIN 產出兩種層級的權重：
1. **Visit-level Attention ($\alpha$)**：反映住院期間哪一天（Day 1, Day 2 ... Day 10）對結局影響最大。
2. **Feature-level Attention ($\beta$)**：反映在關鍵就診日，是哪項檢驗數值（如 Cr, K, WBC）出現異常驅動了風險警訊。

---

## 7. 臨床不平衡處理最佳實踐 (Class Imbalance Best Practices)

臨床電子病歷常面臨正負樣本比例失衡（如 1:9 至 1:20）。經實證消融評估，推薦遵循以下階層化處置原則：

1. **首選：驗證集閾值最佳化 (Post-Hoc Threshold Moving)**
   - 保持訓練損失函數未加權（保留良好校準與極低 Brier Score），在驗證集上透過 **Youden's J Index** ($J = \text{Sens} + \text{Spec} - 1$) 尋找最佳決策截斷點 $c^*$（如 $0.18 \sim 0.25$）。
   - **實證效果**：靈敏度提升至 70%~78%，F1-score 達全場最高（0.60~0.63），且**機率校準失真為 0%**。
2. **謹慎使用：損失函數加權 (`scale_pos_weight` / `pos_weight`)**
   - 雖然在預設 0.5 截斷點下能強迫靈敏度提升至 70%~88%，但會使 **Brier Score 惡化約 60%**，產生的預測機率劇烈偏向 1.0，無法作為客觀的風險分層依據。
3. **重抽樣限制**：
   - SMOTE 與 RUS 僅允許在研發訓練集（Dev Train）執行，嚴禁擴及驗證與測試集。RUS 易因丟棄大量陰性樣本而破壞校準。

---

## 8. 驗證與交付清單 (Delivery Checklist)
- [x] 多中心病歷號加註院區前綴，驗證 0 病患重疊與 0 洩漏。
- [x] 表格資料計算 `lag1`, `lag2`, `slope` 衍生特徵。
- [x] 時序資料以 3D Tensor 格式送入 PyHealth `create_sample_dataset`。
- [x] 8 大模型完成網格超參數調優並保存於 `ablation_tuned_results.json`。
- [x] 產出 300 DPI 論文級消融柱狀圖 (`fig_ablation_matrix_benchmark.png`) 與 ROC/PRC 對比曲線 (`fig_roc_prc_comparison.png`)。
- [x] 完成 6 大類別不平衡處理策略消融，建立機率校準 (Brier Score) 與靈敏度兼顧之閾值最佳化標準。
