"""Restore third-party Antigravity plugins/repos on a new machine.

- 有 git remote 的：git clone 到原位置（已存在就跳過）。
- 沒有 remote 的：從 third_party/gemini-plugins/ 複製（已存在就跳過，不覆蓋）。
用法：python third_party/restore.py [--dry-run] [--home DIR]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGETS = {"gemini_plugins": (".gemini", "config", "plugins"), "gemini_repos": (".gemini", "repos")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    home = Path(args.home)
    inv = json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))
    for key, parts in TARGETS.items():
        base = home.joinpath(*parts)
        for item in inv.get(key, []):
            dst = base / item["name"]
            vendored = HERE / "gemini-plugins" / item["name"]
            if dst.exists():
                print(f"[SKIP] {dst} exists")
            elif item.get("remote"):
                print(f"[CLONE] {item['remote']} -> {dst}")
                if not args.dry_run:
                    subprocess.run(["git", "clone", "--depth", "1", item["remote"], str(dst)], check=False)
            elif vendored.is_dir():
                print(f"[COPY] {vendored} -> {dst}")
                if not args.dry_run:
                    shutil.copytree(vendored, dst)
            else:
                print(f"[MISS] {item['name']}: no remote and not vendored")
    print("MCP servers to configure manually in ~/.gemini/settings.json:", ", ".join(inv.get("gemini_mcp_servers", [])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
