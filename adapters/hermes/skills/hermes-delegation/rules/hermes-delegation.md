# Hermes Delegation Rules

## When to Delegate to Hermes

Delegate to Hermes when **ALL** of the following are true:
- The task is bulk reading, searching, summarizing, format conversion, or repetitive edits.
- The result can be verified by a test, lint, or a short deterministic check.
- The task can be described as a self-contained instruction (no live conversation context needed).

Do **NOT** delegate: architecture decisions, spec changes, evaluation criteria, anything involving secrets or credential files.

## Command Format

Run from the project root in PowerShell:

```powershell
hermes chat -q "<self-contained task, files involved, required output format>"
```

If `hermes` is not on PATH, prepend:
```powershell
$env:PATH += ";C:\Users\user\AppData\Local\hermes\bin"; hermes chat -q "..."
```

## Delegation Rules

1. The task text must include every needed path and constraint; Hermes does not see this conversation.
2. Require Hermes to return only: result summary, list of changed files, any errors. Add "只回傳摘要，不超過 10 行" to keep output short.
3. Do not re-read files Hermes changed; verify with the project's tests or lint.
4. On failure, retry at most **2 times**, adding the short failure reason to the task text. After 2 failures, stop and ask the user.
5. Hermes must not delegate further (max depth = 1).
6. Hermes works only inside the current project folder.

## Model Selection Guide

Run `hermes model` to switch. Choose the cheapest model that fits the task:

| Task type | Recommended model | Reasoning effort |
|---|---|---|
| List files, format conversion, copy-paste | `gemini-flash-lite-latest` | minimal |
| Summarize, search, simple edits | `gemini-flash-lite-latest` | low |
| Code understanding, refactoring | `gemini-flash-latest` | low |
| Complex logic (rare) | `gemini-3.6-flash` | medium |
| Local / free / offline | Ollama `llama3.2:3b` or `qwen2.5-coder:7b` | low |

## Rate Limit Recovery

If Hermes reports `rate limited`, in order:
1. Switch provider: `hermes model` → **16 (Google AI Studio)** → `gemini-flash-lite-latest`
2. Or use local model: `hermes model` → **40 (Local models)** → Ollama (requires `ollama pull <model>` first)

## Future: MCP Bridge (optional, not enabled)

A `hermes-agent-mcp` MCP server can replace shell calls with typed tool calls.
Config path: `C:\Users\user\.gemini\config\mcp_config.json`
Enable only after shell-based delegation is stable.
