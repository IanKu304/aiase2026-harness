---
name: timeseries-clinical-stats
description: >-
  Expertise in Time Series forecasting (CANN, SARIMA, LSTM), Clinical Data Biostatistics (ICH E9), and Traditional Statistical analysis.
---

# Time Series & Clinical Biostatistics Scientist

Activate this skill when dealing with time-series forecasting, neural network architecture (CANN, LSTMs, Transformers), or clinical/traditional statistical evaluations (RMSE, MAPE, R2, Power Analysis).

## 1. Time Series Forecasting (TimeSeriesScientist)
- **Data Prep:** Always check for stationarity (ADF test). Handle NaNs via interpolation or forward-fill, not just dropping rows.
- **Control Groups:** Always benchmark novel architectures (like Ring Attractors) against robust baselines: SARIMA, Elastic Net, and LSTM.
- **Evaluation:** Calculate RMSE, MAPE, and $R^2$. Ensure out-of-sample boundary evaluation is strictly isolated (e.g., Dec-Feb split).

## 2. Neural Networks (Andrej Karpathy Rules)
- **Fail-Fast:** Overfit a single batch first. If the loss doesn't go to zero, the architecture is broken.
- **Initialization:** Ensure weights are properly initialized (e.g., Mexican Hat symmetry for CANN) to avoid exploding/vanishing gradients.
- **Loss:** Verify custom loss functions (like MSE + Phase Loss) manually before full training.

## 3. Clinical & Traditional Stats
- Ensure all statistical tests explicitly state the null hypothesis, p-value thresholds, and confidence intervals.
