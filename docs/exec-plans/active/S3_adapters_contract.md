# S3 + S4 Sprint Contract: Codex / Cursor / Hermes adapters and clinical pack

- Proposed by: Claude (planner), 2026-11-23. User instruction: "auto continue".
- Depends on: S2 (F.1–F.14 of `S2_installer_contract.md` still apply: atomic writes, home bounds, manifest, uninstall).

## 1. Official sources (S3-C02 provenance)

| Agent | Rules | Skills | Hooks | Source |
|---|---|---|---|---|
| Codex CLI | `~/.codex/AGENTS.md` (global) | `~/.agents/skills/<name>/SKILL.md` | `~/.codex/hooks.json` exists upstream, **not implemented** (Codex not installed here, cannot verify) | https://developers.openai.com/codex/guides/agents-md ; https://learn.chatgpt.com/docs/customization/overview ; https://developers.openai.com/codex/config-advanced |
| Cursor | user rule files in `~/.cursor/rules` (local, not synced) | none installed | not implemented (local Cursor 1.4.2 predates hooks) | https://cursor.com/help/customization/rules ; https://cursor.com/docs/rules |
| Hermes Agent | `SOUL.md` in HERMES_HOME (only globally loaded file) | `<HERMES_HOME>/skills/<category>/<name>/SKILL.md` | shell hooks exist upstream (config.yaml), **not implemented** (YAML edit, stdlib only) | https://hermes-agent.nousresearch.com/docs/user-guide/features/context-files ; https://hermes-agent.nousresearch.com/docs/user-guide/features/skills ; https://hermes-agent.nousresearch.com/docs/user-guide/features/hooks |

Guard coverage for Codex/Cursor/Hermes is therefore rules-only; delegation still goes through `agy_guard.py`.

## 2. Behaviour

- `KNOWN_AGENTS` order: `claude, agy, codex, cursor, hermes`. `--agents` accepts all five. Auto-detect is **directory-only** (never PATH):
  - codex: `<home>/.codex/` exists.
  - cursor: `<home>/.cursor/` exists.
  - hermes: HERMES_HOME = first existing of `<home>/.hermes/`, `<home>/AppData/Local/hermes/`. Explicit `--agents hermes` with neither existing uses `<home>/.hermes/`.
- Output per agent as in S2: `[codex] installed` / `[codex] skipped (not detected)` / `[codex] would install`.
- **Portable skill set** = `core/skills/*` minus Claude-only (`agy-delegate`, `grill-me`), plus `packs/clinical/skills/*` when `--packs clinical`. Repo source names, no Claude overlays, `.md` files get `{{RUNTIME_HOME}}` substitution, `__pycache__` excluded. Implement once and share with the antigravity adapter (refactor F.14 logic into `harness/`).
- codex: ManagedBlock `<home>/.codex/AGENTS.md` = substituted `core/rules/AGENTS.md`; one CopyTree per portable skill to `<home>/.agents/skills/<name>/` (other entries in `~/.agents/skills` untouched).
- cursor: whole-file `<home>/.cursor/rules/aiase-harness.mdc` = frontmatter + substituted `core/rules/AGENTS.md`. Frontmatter exactly:
  ```
  ---
  description: AIASE harness global rules (managed by aiase-harness installer)
  alwaysApply: true
  ---
  ```
  With `--packs clinical` also `<home>/.cursor/rules/aiase-clinical.mdc` with `description: Clinical/EHR processing rules (aiase-harness clinical pack)` and `alwaysApply: false`, body = `packs/clinical/rules/EHR_PROCESSING.md`. A new action type for whole-file generated content is allowed (backup + manifest like CopyFile).
- hermes: ManagedBlock `<HERMES_HOME>/SOUL.md` = substituted `core/rules/AGENTS.md`; one CopyTree `<HERMES_HOME>/skills/aiase-harness/` holding the portable skills (category folder owned by the harness). `config.yaml` and other files never touched. `adapters/hermes/skills/*` are NOT installed (already provided by the user's own agy plugin `hermes-delegation`).
- **S4 clinical pack**: `--packs clinical` adds pack skills to every skill target (Claude `~/.claude/skills/<name>`, agy plugin, codex, hermes) and pack rules where a separate rules file exists (agy plugin `rules/`, cursor `aiase-clinical.mdc`). Without the flag no clinical file is installed anywhere. `data_gateway/` stays design-only. Warning text unchanged from F.14.
- Pruning: a reinstall removes targets recorded in the previous manifest that the new plan no longer contains (e.g. clinical skills after dropping `--packs clinical`), restoring that target's pre-install backup if one exists; the manifest is updated accordingly.
- Reinstall is 0 changes; uninstall restores every touched file byte-exactly and removes created dirs.

## 3. Acceptance

- S3-C01: `tests/test_adapters_s3.py` all pass, plus all existing tests (`python -m pytest tests -q` 0 failed).
- S3-C02: table in §1 has an official link per implemented location; ARCHITECTURE §5 updated to match.
- S4-C01: covered by `test_s4_*` in the same file.
- `python core/scripts/sensitive_scan.py` exit 0; `harness_check.py` PASS.
- Deliberate change to S2 behaviour: `test_c18_agy_plugin_clinical_pack` no longer asserts that Claude lacks clinical skills (S4 supersedes), so s2's criteria_hash is re-frozen once.
