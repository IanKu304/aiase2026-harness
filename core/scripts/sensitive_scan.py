#!/usr/bin/env python3
"""
sensitive_scan.py - Scan tracked and untracked-non-ignored files for secrets and denylist terms.
Conforms to docs/exec-plans/active/S1_restructure_contract.md §3.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

BUILTIN_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("anthropic-key", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("google-api-key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("github-pat", re.compile(r"ghp_[A-Za-z0-9]{36}")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("oauth-token", re.compile(r'"(?:access|refresh)Token"\s*:\s*"[^"]{20,}"')),
)


def _reconfigure_io() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def load_denylist(path: Path) -> list[str]:
    """Load case-sensitive denylist terms, skipping blank lines and '#' comments."""
    if not path.is_file():
        return []
    terms: list[str] = []
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        terms.append(raw_line.rstrip("\r\n"))
    return terms


def list_target_files(root: Path) -> list[Path]:
    """List files to scan using git ls-files (--cached --others --exclude-standard)."""
    try:
        proc = subprocess.run(
            [
                "git",
                "-c",
                "core.quotePath=false",
                "-C",
                str(root),
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
            ],
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise RuntimeError(f"failed to invoke git: {exc}") from exc

    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git ls-files exited {proc.returncode}: {err}")

    files: list[Path] = []
    for entry in proc.stdout.split(b"\x00"):
        if not entry:
            continue
        rel = entry.decode("utf-8", errors="replace")
        candidate = root / rel
        if candidate.is_file():
            files.append(candidate)
    return files


def scan_file(path: Path, root: Path, denylist: list[str]) -> list[str]:
    """Scan a single text file; return formatted [SENSITIVE] lines."""
    data = path.read_bytes()
    if b"\x00" in data:
        return []

    rel_posix = path.relative_to(root).as_posix()
    text = data.decode("utf-8", errors="replace")
    hits: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for rule_name, pattern in BUILTIN_RULES:
            if pattern.search(line):
                hits.append(f"[SENSITIVE] {rel_posix}:{lineno}: {rule_name}")
        if denylist:
            for term in denylist:
                if term in line:
                    hits.append(f"[SENSITIVE] {rel_posix}:{lineno}: denylist")
                    break
    return hits


def main(argv: list[str] | None = None) -> int:
    _reconfigure_io()
    default_root = Path(__file__).resolve().parent.parent.parent
    parser = argparse.ArgumentParser(description="Scan repository files for sensitive content.")
    parser.add_argument("--root", type=Path, default=default_root, help="Repository root directory.")
    parser.add_argument("--denylist", type=Path, default=None, help="Path to denylist file.")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    denylist_path = args.denylist if args.denylist is not None else root / "local" / "denylist.txt"

    try:
        files = list_target_files(root)
    except RuntimeError as exc:
        print(f"[SCAN-ERROR] {exc}", file=sys.stderr)
        return 2

    denylist = load_denylist(denylist_path)
    all_hits: list[str] = []
    for file_path in files:
        all_hits.extend(scan_file(file_path, root, denylist))

    if all_hits:
        for hit in all_hits:
            print(hit)
        return 1

    print(f"[SCAN-OK] {len(files)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
