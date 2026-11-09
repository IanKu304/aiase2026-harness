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

### Invariants Guarded:
- **Map Not Manual**: Ensures `AGENTS.md` remains a concise index (< 250 lines) rather than an encyclopedic dumping ground.
- **Table Integrity (C11)**: Detects broken markdown table columns across all `.md` files.
- **Artifact Security (C14)**: Rejects symlinks that could leak local files into published outputs.
- **Metrics Traceability**: Verifies `outputs/metrics_manifest.json` formatting to guarantee that reports cannot hallucinate numbers.
- **Task Schema**: Asserts that `feature_list.json` / `.yml` retains valid structure.

### Interpreting Failures:
When an error is reported (e.g. `[HARNESS-FAIL]`):
1. Locate the exact file and line number indicated by the tool.
2. Fix the formatting or structural violation immediately.
3. Re-run until `[HARNESS-PASS]` is achieved.
