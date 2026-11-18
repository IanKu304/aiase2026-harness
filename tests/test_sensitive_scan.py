"""Tests for core/scripts/sensitive_scan.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCANNER = REPO_ROOT / "core" / "scripts" / "sensitive_scan.py"


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True, capture_output=True)


def _run_scanner(root: Path, denylist: Path | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(SCANNER), "--root", str(root)]
    if denylist is not None:
        cmd.extend(["--denylist", str(denylist)])
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


@pytest.mark.parametrize(
    ("rule_name", "secret"),
    [
        ("anthropic-key", "sk-ant-" + "A1b2C3d4E5" * 3),
        ("google-api-key", "AIza" + "0123456789abcdefABCDEF_-" + "0" * 11),
        ("github-pat", "ghp_" + "a1B2c3D4e5F6" * 3),
        ("private-key", "-----BEGIN RSA " + "PRIVATE KEY-----"),
        ("oauth-token", '"accessToken": "' + "x" * 24 + '"'),
    ],
)
def test_builtin_rules_detect_secrets_without_leaking_value(tmp_path: Path, rule_name: str, secret: str) -> None:
    _init_git_repo(tmp_path)
    target = tmp_path / "config.txt"
    target.write_text(f"token = {secret}\n", encoding="utf-8")
    subprocess.run(["git", "add", "config.txt"], cwd=tmp_path, check=True, capture_output=True)

    res = _run_scanner(tmp_path, tmp_path / "missing_denylist.txt")
    assert res.returncode == 1
    assert f"[SENSITIVE] config.txt:1: {rule_name}" in res.stdout
    assert secret not in res.stdout


def test_denylist_case_sensitive_and_never_echoes_secret(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / "local").mkdir()
    denylist = tmp_path / "local" / "denylist.txt"
    secret_term = "SecretProjectCode42"
    denylist.write_text(f"# comment line\n\n{secret_term}\n", encoding="utf-8")

    (tmp_path / "clean.txt").write_text("secretprojectcode42\n", encoding="utf-8")
    (tmp_path / "dirty.txt").write_text(f"path = /{secret_term}/data\n", encoding="utf-8")
    subprocess.run(["git", "add", "clean.txt", "dirty.txt"], cwd=tmp_path, check=True, capture_output=True)

    res = _run_scanner(tmp_path)
    assert res.returncode == 1
    assert "[SENSITIVE] dirty.txt:1: denylist" in res.stdout
    assert "clean.txt" not in res.stdout
    assert secret_term not in res.stdout


def test_untracked_non_ignored_scanned_and_gitignored_skipped(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / ".gitignore").write_text("ignored.txt\nlocal/\n", encoding="utf-8")
    subprocess.run(["git", "add", ".gitignore"], cwd=tmp_path, check=True, capture_output=True)

    secret = "sk-ant-" + "Z" * 24
    (tmp_path / "ignored.txt").write_text(secret + "\n", encoding="utf-8")
    (tmp_path / "untracked.txt").write_text(secret + "\n", encoding="utf-8")

    res = _run_scanner(tmp_path, tmp_path / "none.txt")
    assert res.returncode == 1
    assert "[SENSITIVE] untracked.txt:1: anthropic-key" in res.stdout
    assert "ignored.txt" not in res.stdout


def test_binary_files_are_skipped(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    secret = b"sk-ant-" + b"B" * 24
    (tmp_path / "blob.bin").write_bytes(b"\x00\x01\x02" + secret)
    subprocess.run(["git", "add", "blob.bin"], cwd=tmp_path, check=True, capture_output=True)

    res = _run_scanner(tmp_path, tmp_path / "none.txt")
    assert res.returncode == 0
    assert "[SCAN-OK] 1 files" in res.stdout


def test_missing_denylist_runs_builtin_only_and_passes_clean_repo(tmp_path: Path) -> None:
    _init_git_repo(tmp_path)
    (tmp_path / "hello.py").write_text("print('ok')\n", encoding="utf-8")
    subprocess.run(["git", "add", "hello.py"], cwd=tmp_path, check=True, capture_output=True)

    res = _run_scanner(tmp_path, tmp_path / "does_not_exist.txt")
    assert res.returncode == 0
    assert "[SCAN-OK] 1 files" in res.stdout


def test_non_git_directory_exits_2(tmp_path: Path) -> None:
    res = _run_scanner(tmp_path)
    assert res.returncode == 2
    assert "[SCAN-ERROR]" in res.stderr
