---
name: harness-consistency-guardian
description: >-
  The mechanical consistency guardian inspired by deusyu C1-C14 and Martin Fowler's feedback flywheels. Executes deterministic repository linters (harness_check.py) to catch documentation rot, markdown table deformities, symlink leaks, and metrics drift before commits and gates.
---

# Harness Consistency Guardian

## Purpose
"Documentation rots; linter rules do not." 
This skill enforces mechanical consistency checks across the repository. It rejects deviations automatically, providing actionable line numbers so that AI agents can self-correct without human micro-management.

---

## Standard Execution Workflow
Run this check at:
1. **Pre-commit / Session Close**: Before declaring a session complete.
2. **Stage Transitions**: At Gate 1, Gate 2, and Gate 3 of the `aiase-2026-orchestrator`.
3. **After Bulk Edits**: Whenever specs or tables are added or modified.

### Command Execution
```bash
python "C:/Users/user/.gemini/config/plugins/A02_aiase-harness/scripts/harness_check.py" .
```

### Invariants Guarded (v2, spec: `docs/exec-plans/harness_check_v2_contract.md`):
- **C1 Map Not Manual**: `AGENTS.md` ≤ 250 lines.
- **C2 Table Integrity**: column counts of every `*.md`, recursively (skips dot-dirs, `node_modules`, `__pycache__`, `venv`).
- **C3 Task Schema**: `feature_list.yml`/`.yaml`/`.json` parses; unique `id`, `stage` ∈ {1,2,3}, `status` ∈ {pending,running,passed,blocked}, known `depends_on`, acyclic DAG, ≥1 `severity: blocker` hard check per task.
- **C4 Criteria Freeze**: tasks with `frozen: true` must carry a `criteria_hash` equal to the recomputed sha256 of their criteria + `tests/` (excluding `tests/_added/`).
- **C5 Artifact Security**: no symlinks anywhere in the tree.
- **C6 Manifest Typing**: `outputs/metrics_manifest.json` leaves are finite numbers.
- **C7 Report Traceability**: every decimal in `outputs/**/*.md` must match a manifest value (rounded; `%` matches `v*100`). Lines containing `harness:ignore` are skipped.

### Freezing criteria (Gate 1)
```bash
python "C:/Users/user/.gemini/config/plugins/A02_aiase-harness/scripts/harness_check.py" . --hash <task_id>
```
Paste the printed hash into the task's `criteria_hash` and set `frozen: true`. Any later edit to that task's criteria or to `tests/` fails C4.

### Protected paths during delegation
Wrap every write-capable Generator call with `scripts/agy_guard.py` (snapshots `tests/` and `docs/product-specs/`, restores them and exits 3 on any change):
```bash
python "C:/Users/user/.gemini/config/plugins/A02_aiase-harness/scripts/agy_guard.py" -- agy -p "..." --mode accept-edits
```

### Interpreting Failures:
When an error is reported (e.g. `[HARNESS-FAIL]`):
1. Locate the exact file and line number indicated by the tool.
2. Fix the formatting or structural violation immediately.
3. Re-run until `[HARNESS-PASS]` is achieved.
