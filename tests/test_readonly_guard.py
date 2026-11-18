"""Tests for readonly_guard.py (run: python -m pytest -q from this folder)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "core" / "guards" / "readonly_guard.py"


def run(payload, sensitive_file: Path | None = None) -> dict:
    data = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    env = dict(os.environ)
    env["READONLY_GUARD_SENSITIVE"] = str(sensitive_file) if sensitive_file else str(HOOK.with_name("__none__.json"))
    r = subprocess.run([sys.executable, "-X", "utf8", str(HOOK)], input=data, capture_output=True, timeout=20, env=env)
    assert r.returncode == 0, r.stderr
    r.stdout.decode("utf-8")  # must be valid UTF-8 (agy aborts otherwise)
    return json.loads(r.stdout)


def cmd(c: str) -> str:
    return run({"toolCall": {"name": "run_command", "args": {"CommandLine": c}}})["decision"]


@pytest.mark.parametrize("c", [
    'Get-ChildItem -Path "src" -Recurse',
    'Get-ChildItem -Path . -Filter "feature_list*"',
    "gci src", "ls", "dir tests", "pwd",
    "git status", "git status --short", "git diff", "git diff --stat",
    "git log --oneline -5", r'Get-ChildItem -Path "D:\Ian\研究\papers"',
])
def test_allow(c):
    assert cmd(c) == "allow"


@pytest.mark.parametrize("c", [
    "Get-Content data/patients.csv", "cat secrets.txt", "type a.txt",
    'Select-String -Path "*.py" -Pattern x', "Remove-Item -Recurse src",
    "rm -rf build", "git push", "git commit -m x", "git checkout main",
    "git reset --hard", "git -c core.pager=calc status", "git diff --output=x.txt",
    "pip install requests", "Invoke-WebRequest http://x", "iex foo",
])
def test_deny(c):
    assert cmd(c) == "deny"


@pytest.mark.parametrize("c", [
    "Get-ChildItem; Remove-Item x", "ls | Remove-Item", "git status && git push",
    "ls > out.txt", "Get-ChildItem $(Remove-Item x)", "ls `\nrm x", "git status\nrm x",
    "python -m pytest -q", "python scripts/run.py", "git show HEAD", "",
])
def test_ask_passthrough(c):
    assert cmd(c) == "ask"


def test_non_command_tools_and_bad_input():
    assert run({"toolCall": {"name": "write_file", "args": {"TargetFile": "x"}}})["decision"] == "ask"
    assert run(b"not json")["decision"] == "ask"
    assert run(b"")["decision"] == "ask"


@pytest.fixture
def sens(tmp_path):
    f = tmp_path / "sens.json"
    f.write_text(json.dumps({"sensitive_workspaces": [r"D:\proj", "D:/Ian/研究/私密"]}, ensure_ascii=False), encoding="utf-8")
    return f


def in_ws(c: str, ws: str, sens_file) -> str:
    p = {"toolCall": {"name": "run_command", "args": {"CommandLine": c}}, "workspacePaths": [ws]}
    return run(p, sens_file)["decision"]


@pytest.mark.parametrize("ws", [r"D:\proj", "d:/proj/v150", r"D:\proj\src", "D:/Ian/研究/私密/x"])
def test_sensitive_workspace_denies_everything_not_read_only(ws, sens):
    assert in_ws("python -m pytest -q", ws, sens) == "deny"
    assert in_ws("python scripts/build_cohort.py", ws, sens) == "deny"
    assert in_ws("Rscript a.R", ws, sens) == "deny"
    assert in_ws("ls; python x.py", ws, sens) == "deny"
    assert in_ws("Get-ChildItem -Path src -Recurse", ws, sens) == "allow"
    assert in_ws("git status", ws, sens) == "allow"


@pytest.mark.parametrize("ws", [r"D:\proj2", r"D:\projson", r"C:\work\proj", "D:/Ian/研究/papers"])
def test_other_workspaces_unaffected(ws, sens):
    assert in_ws("python -m pytest -q", ws, sens) == "ask"
    assert in_ws("Get-Content a.txt", ws, sens) == "deny"


def test_missing_or_broken_sensitive_file_is_safe(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    p = {"toolCall": {"name": "run_command", "args": {"CommandLine": "python x.py"}}, "workspacePaths": [r"D:\proj"]}
    assert run(p, bad)["decision"] == "ask"
    assert run(p, tmp_path / "missing.json")["decision"] == "ask"


def test_real_config_lists_eric():
    example = Path(__file__).resolve().parents[1] / "local" / "sensitive_workspaces.example.json"
    data = json.loads(example.read_text(encoding="utf-8-sig"))
    assert r"D:\path\to\project" in data["sensitive_workspaces"]
