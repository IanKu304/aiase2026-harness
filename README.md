# aiase-harness

可攜式的雙代理 harness：Claude 負責規劃與驗收，Generator（Antigravity / 本機 LLM）負責實作，並以 PreToolUse 護欄、Sprint Contract 和機械化檢查把關。

> 狀態：重構中（S1）。安裝器尚未完成，請先別在正式環境使用。

- 需求：`docs/product-specs/PRD_SPEC.md`
- 架構：`docs/design-docs/ARCHITECTURE.md`
- 進度：`feature_list.yml`、`agent-progress.txt`

預定安裝方式（S2 完成後）：

```powershell
.\install.ps1            # 互動式一鍵安裝
.\install.ps1 --dry-run  # 只列出變更
```
