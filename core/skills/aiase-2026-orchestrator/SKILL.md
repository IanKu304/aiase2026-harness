---
name: aiase-2026-orchestrator
description: >-
  The Master Orchestrator for the AIASE 2026 Least Privilege Spec-Driven Architecture. Automates the full lifecycle from Planning (Stage 1 Jupyter), Execution (Stage 2 Python), to Delivery (Stage 3). Integrates deusyu mechanical linters, Sprint Contracts, and Intentional Compaction. Triggers on `/goal AIASE` or `/plan AIASE`.
---

# AIASE 2026 Orchestrator (Dual-Track Enhanced)

## Purpose
This skill transforms you into the Project Manager (PM) for a strict Spec-Driven Development workflow. You orchestrate a team of specialized sub-agents via a **Three-Stage Pipeline** backed by **GAN Evaluation (Planner-Generator-Evaluator)**, **Sprint Contracts**, **Deterministic Criteria Freezing**, and **Intentional Context Compaction**.

## Standard Operating Procedure (SOP)
Execute steps automatically between Gates. If `feature_list.yml` exists, **resume** execution based on task `status`. 
- `/plan AIASE` stops after Gate 1 (Freezing).
- `/goal AIASE` runs fully to Stage 3 delivery.

---

### Stage 0: Planning & Specification (PM & Planner)
1. **Context & PRD Check:**
   - Verify `docs/product-specs/PRD_SPEC.md` exists and contains core elements (Purpose, Budget, Data Strategy, Edge Cases).
   - If missing, interview the user; if complete, proceed immediately.
2. **Spawn Planner Sub-agent (`pro`, Read-Only):**
   - Decompose PRD into DAG tasks in `feature_list.yml`.
   - Generate test fixtures in `tests/fixtures/good/` and `tests/fixtures/bad/`.
3. **Pre-flight Mechanical Check (Deterministic Guard):**
   - Execute mechanical consistency check (`scripts/harness_check.py` or inline equivalent).
   - Verify: Task schema completeness, >=1 blocker per task, pytest stubs match fixtures.
   - Run pytest stubs against fixtures. If good fails or bad passes, return to Planner (max 2 loops).
4. **Gate 1 (Confirmation & Criteria Freeze):**
   - Present edge cases, token budget check against PRD, and lint results to the user.
   - On user approval:
     - Set task `frozen: true`.
     - Calculate and record `criteria_hash` (sha256 of criteria + `tests/` excluding `tests/_added/`).
     - **Execute Intentional Compaction**: Summarize Stage 0 decisions into `agent-progress.txt`, clear ephemeral thinking, and fork a fresh context for Stage 1.

```yaml
# Schema for feature_list.yml
tasks:
  - id: step01_data_ingestion
    stage: 1                       # 1 (Jupyter Prototype) | 2 (Python Refactor) | 3 (Presentation)
    depends_on: []                 # task ids
    skills: []                     # skills for Generator
    status: pending                # pending | running | passed | blocked
    attempts: 0
    writes: ["data/", "src/step01/"]
    sprint_contract:
      proposed_by: "generator"
      approved_by: "evaluator"
      signed: false
      verification_cmd: "pytest tests/test_t01.py -v"
    evaluation_criteria:
      version: 1
      frozen: false
      criteria_hash: ""
      hard_checks:
        - id: T01-C01
          severity: blocker
          check: {type: schema, target: "", condition: ""} # schema | file_exists | value_in_range | set_contains | invariant | custom_pytest | provenance
          tolerance: {kind: none, value: null, basis: ""}
          fixtures: {good: "tests/fixtures/good/c01", bad: "tests/fixtures/bad/c01"}
          pytest_stub: "tests/test_t01.py::test_name"
      edge_cases: []
      soft_rubric: []              # Stage 3 only
```

---

### Stage 1 & Stage 2: Execution (Generators & Hard Evaluators)

#### 1. Sprint Contract Negotiation (Bilateral Protocol)
Before writing implementation code:
1. **Generator Proposal (`flash`)**: Generator reviews task spec, proposes `sprint_contract` (files to be created, exact verification command, and expected output format).
2. **Evaluator Audit (`flash`, via `sprint-contract-auditor`)**: Evaluator checks for test evasion, hidden assumptions, or missing edge cases.
3. **Contract Sign-off**: Once Evaluator approves, `signed: true` is stamped. Generator is granted implementation execution.

#### 2. Generator Execution & Isolation
- Spawn Generator (`flash`) in isolated workspace.
- Generator has full workspace access, but `tests/` and frozen specs are strictly **READ-ONLY**.
- Generator follows the RPI discipline (Research code slice -> Execute Plan -> Stop when tests pass).
- Must avoid the 40% Dumb Zone: If context exceeds 40%, compress state to disk and continue.

#### 3. Hard Evaluation (GAN Discriminator)
- Evaluator verifies `criteria_hash`. Any mismatch triggers immediate abort, restores `tests/`, increments `attempts`, and alerts PM.
- Execute deterministic verification command. Evaluator added assertions must go to `tests/_added/`.

#### 4. Stage 1 to Stage 2 Auto-Transition (Compaction Boundary)
- Stage 1 is verified in interactive Jupyter Notebook (`.ipynb`).
- Once Stage 1 hard checks pass:
  - **Intentional Compaction Trigger**: Dump key findings to `docs/exec-plans/active/`, reset context to Fresh state.
  - Automatically transition to Stage 2 for deterministic Python (`.py`) modular refactoring.

#### 5. Gate 1.5 (False-Fail & Spec Versioning)
- Max 2 retries per task (`attempts <= 2`).
- **Fix Implementation**: Generator retries with exact failure traceback.
- **Fix Spec**: If spec is flawed, record rationale, increment `version + 1`, user re-approval required.
- **Abort/Descope**: Mark task `blocked`, propagate block to dependent DAG nodes.

---

### Stage 3: Delivery (Presentation Agent & Soft Evaluators)
1. **Gate 2 (Stage 3 Entry & Rubric Freeze):**
   - User approves entry. Freeze `soft_rubric`.
2. **Presentation Agent (`flash`):**
   - Read-only on Stage 2 outputs.
   - **Traceability Rule**: Stage 2 MUST output `outputs/metrics_manifest.json`. The Presentation Agent must use placeholders that are filled directly from the manifest. It CANNOT invent or re-calculate metrics.
3. **Traceability Hard Check:**
   - Programmatic verification ensures every numerical value in the report exists in `metrics_manifest.json`.
4. **Soft Evaluation (`sprint-contract-auditor`):**
   - Evaluator verifies layout quality, originality, and completeness against the frozen rubric.
5. **Gate 2.5 & Gate 3 (Final Delivery):**
   - Run `harness_check.py` mechanical check across all generated artifacts.
   - Commit all changes (`git commit`). Update `agent-progress.txt` and `feature_list.yml`.
