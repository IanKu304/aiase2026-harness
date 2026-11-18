# EHR & Clinical Lab Data Processing Rules

1. **Abnormal vs. Implausible**: When processing lab data, NEVER delete or cap true clinical abnormal values (e.g., WBC=30, eGFR=10) as they represent actual disease states. ONLY clean/remove values that are physiologically IMPLAUSIBLE or system errors (e.g., BMI > 80, RBC > 50 (usually unit errors), or code values like 999, -99).
2. **Missing Medical Records (Dx / Rx / Orders)**:
   - **Order/Dose Counts**: When pivoting from long-format order tables to wide feature tables within a defined observation window, unobserved orders/dosages represent "zero occurrences in this window" and can be imputed with `0`.
   - **Comorbidity & Medical History**: NEVER blindly assume missing records equal "disease-free (0)" across the board. You MUST account for observation windows / lookback periods (e.g., minimum 1-year baseline activity) or distinguish "unrecorded/unknown" from confirmed negative to avoid misclassification caused by fragmented care across different hospitals.
   - **Categorical & Laboratory**: Never use mean/median for binary presence flags. For continuous labs, follow clinical domain logic (e.g., two-stage ffill + bounded MICE) rather than filling with 0.
3. **Data Leakage Prevention**: When applying group-level imputations (like MICE) or Feature Scaling, you MUST split the dataset into Train/Test FIRST. `fit` only on Train, and `transform` on Val/Test.
