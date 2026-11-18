---
name: agentopt-token-router
description: >-
  Heterogeneous model routing and token cost optimization skill based on AIASE 2026 W8 (Columbia DAPLab AgentOpt) and cross-layer levers (L0-L5). Provides data-backed routing rules to pair reasoning models (Pro) and efficient models (Flash) optimally while cutting token waste.
---

# AgentOpt Token Router & Cost Controller

## Purpose
"Blindly deploying the largest model to every role is both wasteful and counter-productive."
Based on Columbia DAPLab's AgentOpt benchmark (81 model pairings across HotpotQA, MathQA, BFCL, and GPQA), this skill defines evidence-based model routing rules and token compression strategies.

---

## 1. The Core AgentOpt Findings (AIASE W8)

1. **Planners Need Compliance Over Raw Power**:
   - In HotpotQA multi-hop benchmarks: Small/Compliant Planner + Strong Solver achieved **74.27%** accuracy, while Large Reasoning Planner (Opus) + Strong Solver fell to **31.71%** (a **42 pp drop**).
   - Reason: Giant reasoning models frequently refuse to delegate tasks, attempting to do everything in a single bloated context.
2. **Cost Multiplier Disparity**:
   - MathQA showed a **118× cost disparity** between all-heavy pipelines and optimized heterogeneous pairings with nearly identical accuracy.
3. **Structured-CoT Thinking Compression**:
   - Imposing strict grammar/FSM constraints on reasoning reduced thinking tokens by **97%** (from 11,553 to 267) while **increasing accuracy by +14 pp** on LiveCodeBench v6.

---

## 2. Standard Model Assignment Matrix

| Pipeline Role | Recommended Tier | Model Example | Primary Function & Constraint |
|---|---|---|---|
| **System Orchestrator / PM** | Tier 2 (Balanced) | Gemini Flash / Claude Sonnet | Task tracking, stage transitions, invoking subagents. |
| **Stage 0 Architecture Planner** | Tier 1 (Reasoning Heavy) | Gemini Pro / Claude Opus | Resolving ambiguous requirements, DAG dependency design, criteria freezing. |
| **Stage 1 / 2 Code Generator** | Tier 3 (Fast / Efficient) | Gemini Flash / Claude Haiku | Atomic code generation strictly matching the frozen spec. Fast, compliant, cheap. |
| **Stage 1 / 2 Hard Evaluator** | Tier 3 (Deterministic) | Python Scripts / Gemini Flash | Running PyTest fixtures, checking criteria hash. No creative thinking needed. |
| **Stage 3 Soft Evaluator** | Tier 2 / 1 (Discerning) | Gemini Flash / Pro | Auditing UI craft, originality, and reporting tone against rubric. |

---

## 3. Token Reduction Levers (L0–L5 Stack)

1. **Context Compaction (Intentional Compaction)**:
   - When cumulative session tokens exceed 40% of the active context window, summarize key findings into `agent-progress.txt` and start a clean sub-turn.
2. **Output Soft Compression**:
   - For routine status updates and tool handoffs, use concise formats (e.g., bulleted diffs or `caveman-mode`) to preserve token budgets.
3. **File-Specific Reading Over Blanket Searches**:
   - Always read precise line ranges (`view_file` with `StartLine`/`EndLine`) instead of dumping entire 1,000-line source files into context.
