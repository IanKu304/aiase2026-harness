# 架構 — aiase-harness

- 狀態：v1 草案（2026-11-18）
- 對應 PRD：`docs/product-specs/PRD_SPEC.md`

## 1. 核心原則

1. **core 是唯一真實來源**。adapter 只負責「搬到哪、轉成什麼格式」，不得複製 core 的內容另行修改。
2. **guard 執行檔與 repo 解耦**。安裝時把 `core/guards/`、`core/scripts/` 複製到 runtime home `~/.aiase-harness/`，各 agent 的 hook 指向該處。repo 移動或刪除都不影響已安裝的護欄。
3. **只動自己管的東西**。每一筆寫入都記在 `~/.aiase-harness/manifest.json`，uninstall 依 manifest 還原。

## 2. 目錄結構

```
aiase-harness/
├─ install.ps1 / install.sh      薄包裝：找 Python → python install.py "$@"
├─ install.py                    安裝器入口（stdlib only）
├─ harness/                      安裝器程式庫（actions、manifest、merge、detect）
├─ core/
│  ├─ rules/AGENTS.md            通用代理規則（給 Codex/Cursor/Hermes）
│  ├─ rules/CLAUDE.global.md     Claude 全域規則（寫入受管區塊）
│  ├─ guards/                    realdata_guard.py、readonly_guard.py、claude_hook_agy_gate.py
│  ├─ scripts/                   agy_guard.py、harness_check.py、sync_skills.py
│  └─ skills/                    通用 skills（orchestrator、grill-me、agy-delegate…）
├─ adapters/
│  ├─ claude-code/   adapter.py、settings.fragment.json、overlays/
│  ├─ antigravity/   adapter.py、hooks.template.json
│  ├─ codex/         adapter.py
│  ├─ cursor/        adapter.py
│  └─ hermes/        adapter.py、skills/（hermes-delegation、local-llm-hermes-integration）
├─ packs/
│  └─ clinical/      skills/、rules/EHR_PROCESSING.md、data_gateway/DESIGN.md
├─ local/            *.example 進版控；其餘 gitignored（敏感路徑、denylist）
├─ tests/            pytest；安裝器測試一律用 tmp HOME
└─ docs/             product-specs / design-docs / exec-plans
```

## 3. 安裝器

### 3.1 CLI

```
python install.py [--agents claude,agy,codex,cursor,hermes | --agents auto]
                  [--packs clinical] [--home DIR] [--dry-run] [--yes] [--uninstall]
```

- `--agents auto`（預設）：各 adapter 的 `detect()` 判斷是否已安裝。
- `--home`：預設使用者家目錄；測試時指向 tmp。
- 未加 `--yes` 時，印出計畫後要求確認（`install.ps1` 雙擊即可走完互動流程，這就是「一鍵」）。

### 3.2 Adapter 介面

```python
# adapters/<name>/adapter.py
NAME: str
def detect(ctx: Context) -> bool: ...
def plan(ctx: Context) -> list[Action]: ...
```

`Context` 含 `repo_root`、`home`、`runtime_home`（= `home/.aiase-harness`）、`packs`。
`Action` 只有四種，全部由 `harness/` 執行，adapter 本身不寫檔：

| Action | 行為 |
|---|---|
| `CopyTree(src, dst)` | 複製目錄；內容相同就跳過 |
| `CopyFile(src, dst)` | 同上，單檔 |
| `MergeJson(dst, fragment, owner_key)` | 把 fragment 合併進 JSON（見 3.3） |
| `ManagedBlock(dst, text)` | 在文字檔中維護 `<!-- aiase-harness:begin -->…<!-- aiase-harness:end -->` 區塊，區塊外不動 |

### 3.3 JSON 合併規則（settings.json、hooks.json）

- 清單型欄位（`permissions.allow`/`deny`、hook 陣列）：以「值完全相等」去重後附加。
- hook 條目辨識：`command` 內含 `.aiase-harness` 路徑者視為受管。重新安裝時先移除舊的受管條目再加新的。
- **遷移**：`command` 內含 `A02_aiase-harness` 或 `~/.claude/hooks/realdata_guard.py`、`~/.gemini/config/hooks/` 舊路徑者，視為舊版受管條目，一併替換（PRD edge case 2）。
- 純量欄位（`env.*`）：目的地已有不同值時不覆蓋，摘要中警告。
- 寫入前備份到 `~/.aiase-harness/backups/<timestamp>/`，路徑記入 manifest。

### 3.4 Manifest 與冪等

`~/.aiase-harness/manifest.json` 記錄：版本（repo commit）、每個 action 的目的地、寫入前的 sha256 與備份路徑。
- 重跑安裝：內容 hash 相同則跳過，結果完全相同（冪等）。
- 中途例外：依 manifest 反向回滾本次已寫入的項目。
- `--uninstall`：刪除 CopyTree/CopyFile 的產物；`MergeJson` 移除受管條目；`ManagedBlock` 移除區塊；最後刪除 runtime home。

## 4. Skill 名稱對映

core 內以原名保存。目的地名稱不同時（例如 `caveman-mode` → `caveman`）由 adapter 的 `SKILL_MAP` 處理。Claude 的 overlay（`adapters/claude-code/overlays/`）沿用現行 `sync_claude_skills.py` 的插入規則。

## 5. 能力對照表（安裝摘要必須如實印出）

| Agent | 規則 | Skills | 機械化護欄 (PreToolUse) | 狀態 |
|---|---|---|---|---|
| Claude Code | `~/.claude/CLAUDE.md` 受管區塊 | `~/.claude/skills/` | ✅ settings.json hooks + deny | 現行，搬遷即可 |
| Antigravity (agy) | `~/.gemini/GEMINI.md` 受管區塊 | `~/.gemini/config/plugins/aiase-harness/skills/` | ✅ `~/.gemini/config/hooks.json`（實測） | S2d 完成 |
| Codex | `~/.codex/AGENTS.md` 受管區塊（[官方](https://developers.openai.com/codex/guides/agents-md)） | `~/.agents/skills/`（[官方](https://learn.chatgpt.com/docs/customization/overview)） | ❌ 僅規則（上游有 `~/.codex/hooks.json`，本機未安裝 Codex 無法實測） | S3 完成 |
| Cursor | `~/.cursor/rules/aiase-harness.mdc`（[官方](https://cursor.com/help/customization/rules)） | 不安裝 | ❌ 僅規則（本機 Cursor 1.4.2 無 hooks） | S3 完成 |
| Hermes / 本機 LLM | `<HERMES_HOME>/SOUL.md` 受管區塊（[官方](https://hermes-agent.nousresearch.com/docs/user-guide/features/context-files)） | `<HERMES_HOME>/skills/aiase-harness/`（[官方](https://hermes-agent.nousresearch.com/docs/user-guide/features/skills)） | ⚠️ 僅規則；委派時靠 `agy_guard.py` 包裝 | S3 完成 |

規則：查不到可靠的 hook API → 該 agent 標為「僅規則」，**不得**宣稱有護欄。

## 6. 搬遷對照表（舊 → 新）

| 舊位置 | 新位置 | 備註 |
|---|---|---|
| A02 `skills/{aiase-2026-orchestrator,agentopt-token-router,caveman-mode,harness-consistency-guardian,sprint-contract-auditor,drawio-architecture}` | `core/skills/` | |
| A02 `skills/{timeseries-clinical-stats,timeseries-xai-guidance}` | `packs/clinical/skills/` | |
| A02 `skills/_disabled/` | 刪除 | git 歷史保留 |
| A02 `rules/AGENTS.md` | `core/rules/AGENTS.md` | 抽換專案名 |
| A02 `rules/EHR_PROCESSING.md` | `packs/clinical/rules/` | |
| A02 `scripts/{agy_guard,harness_check}.py` | `core/scripts/` | |
| A02 `scripts/sync_claude_skills.py` | `core/scripts/sync_skills.py` | 邏輯併入 claude adapter 後可移除 |
| A02 `scripts/claude_hook_agy_gate.py` | `core/guards/` | |
| A02 `claude_overlays/` | `adapters/claude-code/overlays/` | |
| A02 `docs/references/claude_settings_agy_gate.json` | 併入 `adapters/claude-code/settings.fragment.json` | |
| A02 `docs/exec-plans/*.md` | `docs/exec-plans/completed/` | 歷史 contract |
| `~/.claude/CLAUDE.md` | `core/rules/CLAUDE.global.md` | |
| `~/.claude/skills/{agy-delegate,grill-me}` | `core/skills/` | 目前不在 A02 |
| `~/.claude/hooks/realdata_guard.py`、`~/.gemini/config/hooks/realdata_guard.py` | `core/guards/realdata_guard.py` | 兩份先 diff；不同則停下由 Claude 決定 |
| `~/.gemini/config/hooks/{readonly_guard,test_readonly_guard}.py` | `core/guards/`、`tests/` | |
| `~/.gemini/config/hooks/sensitive_workspaces.json` | `local/sensitive_workspaces.example.json` | 路徑換成佔位符 |
| `~/.gemini/config/hooks.json` | `adapters/antigravity/hooks.template.json` | |
| `~/.claude/settings.json`（permissions、hooks、env） | `adapters/claude-code/settings.fragment.json` | 不含個人化欄位（通知等） |
| `~/.claude/tools/data_gateway/DESIGN.md` | `packs/clinical/data_gateway/DESIGN.md` | 抽換專案路徑與名稱 |
| `~/.gemini/config/plugins/{hermes-delegation,local-llm-hermes-integration}` | `adapters/hermes/skills/` | |

## 7. 切換（Cutover）

舊的 A02 與 `~/.claude/hooks` 在 S2 實機驗證通過前**保持原樣**。切換由使用者在 Gate 確認：先 `--dry-run` 檢視，再安裝，最後驗證兩個應被擋的呼叫確實被擋，才退役 A02。
