# Changelog - EHR Preprocessing Toolkit

All notable changes to the `ehr-preprocessing-toolkit` plugin are documented in this file.

## [1.2.0] - 2026-10-22

### Added
- **New Skill: `ehr-table1-patient-characteristics`**:
  - Publication-grade Table 1 baseline patient characteristics generation from cleaned EHR clinical data.
  - Multi-center stratified layout: SHH, WFH, TMU side-by-side with Outcome = 0 vs Outcome = 1 and P-values.
  - Dual statistical testing engine: Student's t-test / Wilcoxon rank-sum for continuous variables (`mean (SD)`), Chi-square / Fisher's exact test for categorical variables (`n (%)`).
  - Standardized Admission Day 0 Strict baseline timing rule (Day >= 1 blood draws counted strictly as Missing).
  - Single-page A4 landscape PDF layout guidelines with zero unwanted page breaks.
  - Publication-ready figure generation (Fig 1~Fig 4, 300 DPI).
- **Reusable Automation Script (`scripts/generate_table1_pipeline.py`)**:
  - Full end-to-end Python pipeline module encapsulating cohort filtering, Day 0 rule, statistical tests, HTML/PDF rendering, and Excel export.
- **Example Script (`examples/Python/02_ehr_table1_generation.py`)**.

## [1.1.0] - 2026-10-07

### Added
- **Unit Testing Suite (`test_derived_equations.py`)**:
  - Validates mathematical correctness of BMI and race-free 2021 CKD-EPI eGFR against independent theoretical calculations and external clinical reference points (NKF/ASN standards).
  - Added boundary condition tests for $S_{\text{cr}} = \kappa$ where $\min/\max$ ratios degenerate to $1.0$.
  - Added unit test assertion enforcing patient-level static height across all time windows.
- **Data Audit Diagnostic Tool (`validate_on_real_data.py`)**:
  - Independent script to profile real/simulated EHR tables for missingness, unit errors (RBC $>10^6$, WBC $>10^3$), implausible bounds (Cr $\ge 15.0$), and reference flag discrepancy warnings.

### Changed
- **Derived Variables Recalculation**:
  - Fixed eGFR equation across Python, R, and SAS examples to standard 2021 CKD-EPI Creatinine Equation (Race-free), replacing flawed single-decay approximation.
  - Fixed synthetic patient height generation to be time-invariant (constant per patient across all windows), eliminating spurious BMI jumps.
  - Refined synthetic weight generation in Python pipeline to follow smooth clinical random walks ($\pm 0.5\sim 1.5$ kg) rather than independent uniform draws.
- **Rule Harmonization**:
  - Disentangled data cleaning into strict two-tier logic: identifiable unit scaling vs. unidentifiable implausible bounds converted to `NaN`.
  - Converted strict deletion on `CREAT >= 1.2 & NORMAL != H` into diagnostic audit warnings to prevent accidental data loss from inconsistent hospital reference flags.
- **Verification Tagging**:
  - Differentiated database documentation into `[name verified]` (columns confirmed in official codebook) and `[semantics verified]` / `[unverified]`.
  - Explicitly marked SAS Macro example as `[UNTESTED / TEMPLATE ONLY]` since it was not compiled in an authorized SAS environment.
- **Skill Structure & Governance**:
  - Refined Skill YAML descriptions into trigger-oriented phrasing.
  - Expanded Step-by-Step Procedures from single-line references into actionable 5-step clinical workflows.
  - Removed placeholder author/license tags from Skill metadata and sanitized hardcoded local filesystem paths (`D:\...`).
