#!/usr/bin/env python3
"""
harness_check.py - AIASE 2026 x deusyu Mechanical Consistency Guardian
Deterministic repository and artifact consistency checker.
"""

import sys
import os
import re
import json
from pathlib import Path

# Safe encoding handling for Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def check_agents_md(root_dir: Path) -> list:
    errors = []
    agents_file = root_dir / "AGENTS.md"
    if not agents_file.exists():
        return errors

    try:
        lines = agents_file.read_text(encoding="utf-8").splitlines()
        if len(lines) > 250:
            errors.append(f"AGENTS.md has {len(lines)} lines (exceeds 250-line 'Map not Manual' limit). Consider splitting into docs/.")
    except Exception as e:
        errors.append(f"Failed to read AGENTS.md: {e}")
    return errors

def split_table_row(line: str):
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|")):
        return None
    # Mask backtick code spans
    masked = re.sub(r"`[^`]*`", lambda m: "X" * len(m.group(0)), s)
    # Mask escaped pipes
    masked = re.sub(r"\\\|", "XX", masked)
    cols = [c.strip() for c in masked.split("|")[1:-1]]
    return cols

def check_markdown_tables(root_dir: Path) -> list:
    errors = []
    search_dirs = [root_dir]
    if (root_dir / "docs").exists():
        search_dirs.append(root_dir / "docs")
    
    md_files = []
    for d in search_dirs:
        md_files.extend(list(d.glob("*.md")))

    for f in md_files:
        if ".git" in f.parts or "node_modules" in f.parts:
            continue
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            in_table = False
            expected_cols = None
            for idx, line in enumerate(lines, 1):
                cols = split_table_row(line)
                if cols is not None:
                    if not in_table:
                        in_table = True
                        expected_cols = len(cols)
                    else:
                        # Skip delimiter line |---|---|
                        if all(re.match(r"^:?-+:?$", c) for c in cols):
                            continue
                        if len(cols) != expected_cols:
                            errors.append(f"{f.name}:{idx} Table column mismatch (expected {expected_cols}, got {len(cols)})")
                else:
                    in_table = False
                    expected_cols = None
        except Exception:
            pass
    return errors

def check_feature_list(root_dir: Path) -> list:
    errors = []
    fl_json = root_dir / "feature_list.json"
    if fl_json.exists():
        try:
            data = json.loads(fl_json.read_text(encoding="utf-8"))
            if not isinstance(data, (dict, list)):
                errors.append("feature_list.json root must be an object or array.")
        except Exception as e:
            errors.append(f"feature_list.json invalid JSON: {e}")
    return errors

def check_no_symlinks(root_dir: Path) -> list:
    errors = []
    for p in root_dir.glob("*"):
        if p.name.startswith("."):
            continue
        if p.is_symlink():
            errors.append(f"Forbidden symlink detected: {p.name} (C14 violation)")
    return errors

def check_metrics_manifest(root_dir: Path) -> list:
    errors = []
    manifest_file = root_dir / "outputs" / "metrics_manifest.json"
    if manifest_file.exists():
        try:
            data = json.loads(manifest_file.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                errors.append("outputs/metrics_manifest.json must be a JSON object mapping metric names to values.")
        except Exception as e:
            errors.append(f"Invalid outputs/metrics_manifest.json: {e}")
    return errors

def main():
    root = Path.cwd()
    if len(sys.argv) > 1:
        root = Path(sys.argv[1]).resolve()

    print(f"[HARNESS-CHECK] Scanning workspace at: {root}")
    all_errors = []
    
    all_errors.extend(check_agents_md(root))
    all_errors.extend(check_markdown_tables(root))
    all_errors.extend(check_feature_list(root))
    all_errors.extend(check_no_symlinks(root))
    all_errors.extend(check_metrics_manifest(root))

    if all_errors:
        print(f"\n[HARNESS-FAIL] Found {len(all_errors)} mechanical violations:")
        for err in all_errors:
            print(f"  [!] {err}")
        sys.exit(1)
    else:
        print("\n[HARNESS-PASS] All mechanical invariants validated successfully.")
        sys.exit(0)

if __name__ == "__main__":
    main()
