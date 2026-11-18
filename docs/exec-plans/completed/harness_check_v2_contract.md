# Sprint Contract — harness_check.py v2

- **Task ID**: harness_check_v2
- **Target Files**: `scripts/harness_check.py`（唯一可改的檔案）
- **Read-only**: `tests/`, `docs/`, `rules/`, `skills/`
- **Verification Command**: `python -m pytest tests/test_harness_check.py -q`
- **Deps**: Python stdlib + PyYAML（`.yml` 存在但無 PyYAML → 回報錯誤，不可當成 PASS）

## CLI
- `harness_check.py [ROOT]`：檢查。全過 → 印 `[HARNESS-PASS]`、exit 0；否則印 `[HARNESS-FAIL]`，每個違規一行 `  [!] <posix 相對路徑>[:<行號>] <訊息>`，exit 1。
- `harness_check.py [ROOT] --hash TASK_ID`：stdout 最後一行只印 64 位小寫 hex，exit 0。找不到 feature_list 或 task → exit 2。

## 不變量
| ID | 檢查 | 錯誤訊息須含 |
|---|---|---|
| C1 | `AGENTS.md` ≤ 250 行 | `AGENTS.md` |
| C2 | 遞迴掃描所有 `*.md` 表格欄數一致（略過 `.`開頭目錄、`node_modules`、`__pycache__`、`venv`） | 相對路徑 + 行號 + `column` |
| C3 | `feature_list.yml`/`.yaml`/`.json`：可解析；根為 mapping 且有 `tasks` list；每個 task：`id` 唯一字串、`stage`∈{1,2,3}、`status`∈{pending,running,passed,blocked}、`depends_on` 只能指向存在的 id、依賴圖無環、`evaluation_criteria.hard_checks` 至少一個 `severity: blocker` | task id，以及 `duplicate` / `stage` / `status` / `unknown dependency` / `cycle` / `blocker` / `parse` 之一 |
| C4 | `evaluation_criteria.frozen: true` 時 `criteria_hash` 必須等於重算值 | `criteria_hash mismatch` |
| C5 | 遞迴禁止 symlink（略過 `.` 開頭目錄，不跟隨 symlink 目錄） | `symlink` |
| C6 | `outputs/metrics_manifest.json` 為 object；葉值必須是有限數值（bool 不算），允許巢狀 object | key 路徑 |
| C7 | manifest 存在時，`outputs/**/*.md` 中每個小數（`\d+\.\d+`，可帶 `-` 與 `%`）必須能對到 manifest 某葉值：`round(v, d)` 或（帶 `%` 時）`round(v*100, d)` 等於該數，d 為小數位數。含 `harness:ignore` 的行略過 | 相對路徑 + 行號 + `untraceable` + 該數字 |

## criteria_hash 演算法
sha256 依序餵入：
1. task 的 `evaluation_criteria` 去掉 `criteria_hash`、`frozen` 後的 canonical JSON（`sort_keys=True, ensure_ascii=False, separators=(",",":")`）
2. `tests/` 下所有檔案（排除 `tests/_added/`、`__pycache__`、`.pytest_cache`），依 posix 相對路徑排序，每個檔案餵 `relpath + "\0" + 內容(CRLF→LF) + "\0"`

## 品質
不准 bare `except` 或吞掉錯誤：讀檔失敗要列為違規。函式有型別註記。每項檢查是獨立函式，回傳 `list[str]`。
