# Cursor Adapter

Adapter for Cursor (`cursor`).

- **Detection**: `<home>/.cursor/` directory exists.
- **Rules**: Writes `<home>/.cursor/rules/aiase-harness.mdc` with `alwaysApply: true` frontmatter and `core/rules/AGENTS.md` (`{{RUNTIME_HOME}}` substituted).
- **Clinical Pack**: When `--packs clinical` is enabled, also writes `<home>/.cursor/rules/aiase-clinical.mdc` (`alwaysApply: false`) from `packs/clinical/rules/EHR_PROCESSING.md`.
- **Skills & Guards**: Rules-only (no skills or hooks installed).
