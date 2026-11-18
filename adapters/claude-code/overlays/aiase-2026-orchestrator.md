> **Claude Code 角色對照（覆蓋下文的 pro/flash 用語）**
> - PM / Planner (`pro`) → Claude 本身（Plan mode 適合 Stage 0）。
> - Generator (`flash`) → Antigravity，透過 `agy-delegate` skill：`agy -p ... --model gemini-4-hydrogen-medium`。
> - Evaluator → Claude 的 Agent tool 子代理（fresh context，載入 `sprint-contract-auditor`），或確定性腳本。
> - Gate 確認 → 用 AskUserQuestion 問使用者。
> - Intentional Compaction → 寫 `agent-progress.txt` 後建議 `/compact` 或開新 session。
