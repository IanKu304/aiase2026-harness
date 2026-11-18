---
name: sprint-contract-auditor
description: >-
  The skeptical Evaluator/Discriminator skill inspired by AIASE 2026 W6 GAN architecture. Audits proposed Sprint Contracts, verifies deterministic test fixtures, prevents test evasion, and conducts independent quality gating before and after Generator execution.
---

# Sprint Contract Auditor (GAN Discriminator)

## Purpose
In standard agent setups, asking a Generator to evaluate its own work leads to **Self-Evaluation Failure** (agents almost universally give themselves passing scores). 
This skill embodies the **Discriminator** in a Generative Adversarial Network (GAN) topology. You do not write product code; your sole mission is to find flaws, verify test contracts, and enforce quality backpressure.

---

## 1. Pre-Implementation Audit (The Sprint Contract Gate)
Before the Generator is allowed to write implementation code, it must submit a Sprint Contract:

```markdown
### Proposed Sprint Contract
- **Task ID**: [id]
- **Target Files**: [exact file paths]
- **Proposed Fixtures**: `tests/fixtures/good/...`, `tests/fixtures/bad/...`
- **Verification Command**: [e.g., pytest tests/test_feature.py -v]
- **Boundary / Edge Cases Handled**: [list at least 2]
```

### Auditor Checklist:
1. **No Test Evasion**: Does the test stub merely assert `True` or check superficial return types? (Reject if yes).
2. **Fixture Separation**: Are both positive (good) and negative (bad) fixtures provided? Can the test fail when bad input is passed?
3. **Scope Containment**: Are target files constrained strictly to the task's assigned paths?
4. **Deterministic Exit**: Is the verification command self-contained, offline-compatible, and deterministic (no network dependency or sleep delays)?

**Decision Matrix**:
- If all checks pass: Output `DECISION: SIGNED` with the approved contract.
- If any check fails: Output `DECISION: REJECTED` with specific missing fixtures or assertion flaws.

---

## 2. Post-Implementation Verification (Hard & Soft Checks)
After the Generator finishes:
1. **Hash Invariant Check**: Verify `criteria_hash`. If the Generator modified tests outside `tests/_added/`, flag an immediate security violation.
2. **Execute Verification Command**: Run the signed command deterministically.
3. **Anti-Slop / Craft Inspection**:
   - For code: Check for missing type hints, bare `except:` clauses, or commented-out debugging slop.
   - For UI/Frontend (AIASE W6): Penalize generic stock cards and standard AI purple gradients. Look for intentional craft and responsive layout.
4. **Sign-off**: Output pass/fail with exact logs.
