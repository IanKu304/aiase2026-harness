# Hermes / Local LLM Adapter

Adapter for Hermes Agent (`hermes`).

- **Detection**: First existing directory of `<home>/.hermes/` or `<home>/AppData/Local/hermes/` (`HERMES_HOME`). Explicit `--agents hermes` defaults to `<home>/.hermes/` when neither exists.
- **Rules**: Manages a `<!-- aiase-harness:begin -->` ... `<!-- aiase-harness:end -->` block in `<HERMES_HOME>/SOUL.md` from `core/rules/AGENTS.md` with `{{RUNTIME_HOME}}` substituted.
- **Skills**: Installs portable skills (and `packs/clinical/skills/*` when `--packs clinical` is enabled) into `<HERMES_HOME>/skills/aiase-harness/`. `config.yaml` and other skill categories are untouched. `adapters/hermes/skills/*` are not installed.
- **Guards**: Rules-only (no hooks).
