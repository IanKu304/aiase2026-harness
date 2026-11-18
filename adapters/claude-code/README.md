# Claude Code Adapter

Manages installation of AIASE harness rules, skills, overlays, and PreToolUse hooks into `~/.claude/`.

- `settings.fragment.json`: Permissions (`allow`/`deny`), `PreToolUse` hooks, and telemetry `env` fragment merged into `~/.claude/settings.json`.
- `overlays/`: Claude-specific inserts merged into `SKILL.md` during skill sync.
- `adapter.py`: Installer adapter implementation (scheduled for Sprint S2).
