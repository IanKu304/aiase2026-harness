# Codex Adapter

Adapter for the OpenAI Codex CLI (`codex`).

- **Detection**: `<home>/.codex/` directory exists.
- **Rules**: Manages a `<!-- aiase-harness:begin -->` ... `<!-- aiase-harness:end -->` block in `<home>/.codex/AGENTS.md` from `core/rules/AGENTS.md` with `{{RUNTIME_HOME}}` substituted.
- **Skills**: Installs each portable skill into `<home>/.agents/skills/<name>/` (including `packs/clinical/skills/*` when `--packs clinical` is enabled). Other entries in `~/.agents/skills/` are left untouched.
- **Guards**: Rules-only (no hooks).
