# Local Machine Configuration

Holds machine-specific configuration templates (`*.example*`) and gitignored local files.

- `sensitive_workspaces.example.json`: Template for `readonly_guard.py` sensitive workspace paths.
- Local overrides such as `denylist.txt` and `sensitive_workspaces.json` are gitignored and never committed.
