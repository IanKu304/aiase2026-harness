"""Black-box acceptance tests for S3 (Codex/Cursor/Hermes adapters) and S4 (clinical pack).

Contract: docs/exec-plans/active/S3_adapters_contract.md. Only invokes install.py via subprocess.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
INSTALLER = REPO / "install.py"
FIXTURES = REPO / "tests" / "fixtures" / "installer"
BEGIN = "<!-- aiase-harness:begin -->"
END = "<!-- aiase-harness:end -->"

PORTABLE = {
    "agentopt-token-router",
    "aiase-2026-orchestrator",
    "caveman-mode",
    "drawio-architecture",
    "harness-consistency-guardian",
    "sprint-contract-auditor",
    "diagram-design",
    "drawio",
    "drawio-academic-skills",
    "frontend-design",
    "genoffice",
    "paper-neural-architect",
}
CLINICAL = {"timeseries-clinical-stats", "timeseries-xai-guidance"}
CURSOR_HEADER = (
    "---\n"
    "description: AIASE harness global rules (managed by aiase-harness installer)\n"
    "alwaysApply: true\n"
    "---\n"
)
CLINICAL_HEADER = (
    "---\n"
    "description: Clinical/EHR processing rules (aiase-harness clinical pack)\n"
    "alwaysApply: false\n"
    "---\n"
)


def _norm(text: str) -> str:
    return text.replace("\r\n", "\n")


def _tree(root: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for p in root.rglob("*"):
        if p.is_file():
            out.append((p.relative_to(root).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest()))
    return sorted(out)


def _home(tmp_path: Path) -> tuple[Path, Path]:
    home = tmp_path / "home"
    shutil.copytree(FIXTURES / "home", home)
    local = tmp_path / "local"
    shutil.copytree(FIXTURES / "local", local)
    return home, local


def _run(home: Path, local: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(INSTALLER), "--home", str(home), "--local-dir", str(local), "--yes", *extra],
        cwd=str(REPO),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=os.environ.copy(),
        check=False,
    )


def _ok(proc: subprocess.CompletedProcess[str]) -> list[str]:
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout.strip().splitlines()


def _rules(runtime_posix: str) -> str:
    text = (REPO / "core" / "rules" / "AGENTS.md").read_text(encoding="utf-8")
    return _norm(text.replace("{{RUNTIME_HOME}}", runtime_posix)).strip()


def _assert_clean(root: Path) -> None:
    for f in root.rglob("*"):
        if f.is_file():
            data = f.read_bytes()
            assert b"{{RUNTIME_HOME}}" not in data and b"A02_aiase-harness" not in data, f


def _skill_dirs(root: Path) -> set[str]:
    return {d.name for d in root.iterdir() if d.is_dir()} if root.is_dir() else set()


def _roundtrip(home: Path, local: Path, before: list[tuple[str, str]], *extra: str) -> None:
    again = _ok(_run(home, local, *extra))
    assert again[-1] == "[SUMMARY] 0 changes"
    _ok(_run(home, local, "--uninstall"))
    assert _tree(home) == before


# ---- detection ----

def test_s3_new_agents_skipped_when_not_detected(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    lines = _ok(_run(home, local))
    for name in ("codex", "cursor", "hermes"):
        assert f"[{name}] skipped (not detected)" in lines
    for rel in (".codex", ".agents", ".cursor", ".hermes", "AppData"):
        assert not (home / rel).exists(), rel


def test_s3_dry_run_reports_would_install(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    for rel in (".codex", ".cursor", ".hermes"):
        (home / rel).mkdir()
    before = _tree(home)
    lines = _ok(_run(home, local, "--dry-run"))
    for name in ("codex", "cursor", "hermes"):
        assert f"[{name}] would install" in lines
    assert _tree(home) == before


# ---- codex ----

def test_s3_codex_rules_and_skills(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    (home / ".codex").mkdir()
    mine = home / ".agents" / "skills" / "my-own-skill"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_bytes(b"---\nname: my-own-skill\n---\nmine\n")
    before = _tree(home)

    lines = _ok(_run(home, local))
    assert "[codex] installed" in lines
    runtime_posix = (home / ".aiase-harness").resolve().as_posix()

    agents_md = (home / ".codex" / "AGENTS.md").read_text(encoding="utf-8")
    assert BEGIN in agents_md and END in agents_md
    assert _rules(runtime_posix) in _norm(agents_md)

    skills = home / ".agents" / "skills"
    assert _skill_dirs(skills) == PORTABLE | {"my-own-skill"}
    assert (mine / "SKILL.md").read_bytes() == b"---\nname: my-own-skill\n---\nmine\n"
    _assert_clean(home / ".codex")
    _assert_clean(skills)
    _roundtrip(home, local, before)


def test_s3_codex_explicit_agent_without_dir(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    before = _tree(home)
    lines = _ok(_run(home, local, "--agents", "codex"))
    assert "[codex] installed" in lines
    assert (home / ".codex" / "AGENTS.md").is_file()
    assert not (home / ".claude" / "skills").exists()
    _ok(_run(home, local, "--uninstall"))
    assert _tree(home) == before
    assert not (home / ".codex").exists() and not (home / ".agents").exists()


# ---- cursor ----

def test_s3_cursor_user_rule_file(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    (home / ".cursor").mkdir()
    (home / ".cursor" / "mcp.json").write_bytes(b'{"mcpServers": {}}\n')
    before = _tree(home)

    lines = _ok(_run(home, local))
    assert "[cursor] installed" in lines
    runtime_posix = (home / ".aiase-harness").resolve().as_posix()
    mdc = _norm((home / ".cursor" / "rules" / "aiase-harness.mdc").read_text(encoding="utf-8"))
    assert mdc.startswith(CURSOR_HEADER)
    assert mdc[len(CURSOR_HEADER):].strip() == _rules(runtime_posix)
    assert not (home / ".cursor" / "rules" / "aiase-clinical.mdc").exists()
    assert (home / ".cursor" / "mcp.json").read_bytes() == b'{"mcpServers": {}}\n'
    _assert_clean(home / ".cursor")
    _roundtrip(home, local, before)


# ---- hermes ----

@pytest.mark.parametrize("hermes_rel", [".hermes", "AppData/Local/hermes"])
def test_s3_hermes_soul_and_skills(tmp_path: Path, hermes_rel: str) -> None:
    home, local = _home(tmp_path)
    hh = home / hermes_rel
    hh.mkdir(parents=True)
    (hh / "SOUL.md").write_bytes(b"I am Hermes.\n")
    (hh / "config.yaml").write_bytes(b"model: x\n")
    (hh / "skills" / "research" / "arxiv").mkdir(parents=True)
    (hh / "skills" / "research" / "arxiv" / "SKILL.md").write_bytes(b"user skill\n")
    before = _tree(home)

    lines = _ok(_run(home, local))
    assert "[hermes] installed" in lines
    runtime_posix = (home / ".aiase-harness").resolve().as_posix()
    soul = _norm((hh / "SOUL.md").read_text(encoding="utf-8"))
    assert soul.startswith("I am Hermes.\n")
    assert BEGIN in soul and _rules(runtime_posix) in soul
    assert _skill_dirs(hh / "skills" / "aiase-harness") == PORTABLE
    assert (hh / "config.yaml").read_bytes() == b"model: x\n"
    assert (hh / "skills" / "research" / "arxiv" / "SKILL.md").read_bytes() == b"user skill\n"
    _assert_clean(hh / "skills" / "aiase-harness")
    _roundtrip(home, local, before)


def test_s3_hermes_prefers_dot_hermes(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    (home / ".hermes").mkdir()
    (home / "AppData" / "Local" / "hermes").mkdir(parents=True)
    _ok(_run(home, local))
    assert (home / ".hermes" / "SOUL.md").is_file()
    assert not (home / "AppData" / "Local" / "hermes" / "SOUL.md").exists()


# ---- S4 clinical pack ----

def test_s4_clinical_pack_everywhere(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    for rel in (".codex", ".cursor", ".hermes"):
        (home / rel).mkdir()
    before = _tree(home)

    _ok(_run(home, local, "--packs", "clinical"))
    assert CLINICAL <= _skill_dirs(home / ".claude" / "skills")
    assert CLINICAL <= _skill_dirs(home / ".gemini" / "config" / "plugins" / "aiase-harness" / "skills")
    assert _skill_dirs(home / ".agents" / "skills") == PORTABLE | CLINICAL
    assert _skill_dirs(home / ".hermes" / "skills" / "aiase-harness") == PORTABLE | CLINICAL
    mdc = _norm((home / ".cursor" / "rules" / "aiase-clinical.mdc").read_text(encoding="utf-8"))
    assert mdc.startswith(CLINICAL_HEADER)
    ehr = _norm((REPO / "packs" / "clinical" / "rules" / "EHR_PROCESSING.md").read_text(encoding="utf-8")).strip()
    assert mdc[len(CLINICAL_HEADER):].strip() == ehr
    # Installed targets only: .aiase-harness/backups legitimately keeps pre-install bytes.
    for rel in (".claude/skills", ".gemini/config/plugins/aiase-harness", ".agents", ".codex", ".cursor", ".hermes"):
        _assert_clean(home / rel)
    _roundtrip(home, local, before, "--packs", "clinical")


def test_s4_no_clinical_files_without_pack(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    for rel in (".codex", ".cursor", ".hermes"):
        (home / rel).mkdir()
    _ok(_run(home, local))
    names = {p.name for p in home.rglob("*")}
    assert not (names & (CLINICAL | {"EHR_PROCESSING.md", "aiase-clinical.mdc"}))


def test_s4_removing_pack_on_reinstall_removes_clinical(tmp_path: Path) -> None:
    home, local = _home(tmp_path)
    (home / ".codex").mkdir()
    _ok(_run(home, local, "--packs", "clinical"))
    _ok(_run(home, local))
    names = {p.name for p in home.rglob("*") if ".aiase-harness" not in p.parts}
    assert not (names & CLINICAL)
