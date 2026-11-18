"""Acceptance tests for agy_guard / claude_hook_agy_gate / sync_claude_skills
(see docs/exec-plans/guard_and_sync_contract.md). Owned by the Evaluator."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[1]
GUARD = PLUGIN / "core" / "scripts" / "agy_guard.py"
HOOK = PLUGIN / "core" / "guards" / "claude_hook_agy_gate.py"
SYNC = PLUGIN / "core" / "scripts" / "sync_skills.py"
PY = sys.executable


def run(script: Path, *args: str, stdin: str | None = None, cwd: Path | None = None):
    return subprocess.run([PY, str(script), *args], input=stdin, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", cwd=cwd)


# ================= agy_guard =================
@pytest.fixture
def proj(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("assert 1\n", encoding="utf-8")
    (tmp_path / "docs" / "product-specs").mkdir(parents=True)
    (tmp_path / "docs" / "product-specs" / "PRD.md").write_text("spec\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    return tmp_path


def guard(proj: Path, code: str, *extra: str):
    return run(GUARD, "--root", str(proj), *extra, "--", PY, "-c", code)


def test_guard_pass_and_passthrough_exit(proj):
    r = guard(proj, "open('src/x.py','w').write('ok'); import sys; sys.exit(5)")
    assert r.returncode == 5, r.stdout + r.stderr
    assert "[GUARD-PASS]" in r.stdout
    assert (proj / "src" / "x.py").read_text() == "ok"  # non-protected writes kept


def test_guard_restores_modified_test(proj):
    r = guard(proj, "open('tests/test_a.py','w').write('assert True  # evaded\\n')")
    assert r.returncode == 3
    assert "[GUARD-FAIL]" in r.stdout and "tests/test_a.py" in r.stdout and "restored" in r.stdout
    assert (proj / "tests" / "test_a.py").read_text(encoding="utf-8") == "assert 1\n"


def test_guard_restores_deleted_and_removes_added(proj):
    code = ("import os; os.remove('tests/test_a.py'); os.makedirs('tests/sub', exist_ok=True);"
            "open('tests/sub/new.py','w').write('x')")
    r = guard(proj, code)
    assert r.returncode == 3
    assert "tests/test_a.py" in r.stdout and "tests/sub/new.py" in r.stdout
    assert (proj / "tests" / "test_a.py").read_text(encoding="utf-8") == "assert 1\n"
    assert not (proj / "tests" / "sub" / "new.py").exists()


def test_guard_protects_product_specs_by_default(proj):
    r = guard(proj, "open('docs/product-specs/PRD.md','w').write('changed')")
    assert r.returncode == 3 and "docs/product-specs/PRD.md" in r.stdout
    assert (proj / "docs" / "product-specs" / "PRD.md").read_text(encoding="utf-8") == "spec\n"


def test_guard_custom_protect(proj):
    r = guard(proj, "open('src/y.py','w').write('z')", "--protect", "src")
    assert r.returncode == 3 and "src/y.py" in r.stdout
    assert not (proj / "src" / "y.py").exists()


def test_guard_violation_overrides_success_exit(proj):
    r = guard(proj, "open('tests/test_a.py','a').write('#');import sys;sys.exit(0)")
    assert r.returncode == 3


def test_guard_ignores_pycache(proj):
    r = guard(proj, "import os;os.makedirs('tests/__pycache__');open('tests/__pycache__/a.pyc','w').write('x')")
    assert r.returncode == 0, r.stdout


def test_guard_command_not_found(proj):
    r = run(GUARD, "--root", str(proj), "--", "definitely-not-a-real-cmd-xyz")
    assert r.returncode == 127 and "command not found" in r.stdout


def test_guard_no_command(proj):
    assert run(GUARD, "--root", str(proj), "--").returncode == 2


# ================= hook =================
def hook(cmd: str, tool: str = "Bash"):
    return run(HOOK, stdin=json.dumps({"tool_name": tool, "tool_input": {"command": cmd}}))


@pytest.mark.parametrize("cmd", [
    'agy -p "write code" --model gemini-3.8-flash-medium --mode accept-edits',
    'cd /c/proj && agy -p "x" --mode accept-edits 2>&1 | tail -30',
    'agy -c -p "continue"',
    'agy.exe --print "x"',
    'ls; agy -p "x"',
    '(agy -p "x")',
])
def test_hook_blocks_unguarded_agy(cmd):
    r = hook(cmd)
    assert r.returncode == 2, cmd
    assert "agy_guard.py" in r.stderr


@pytest.mark.parametrize("cmd", [
    'agy -p "review only" --mode plan --model gemini-4-argon-medium',
    'python "C:/x/scripts/agy_guard.py" -- agy -p "write" --mode accept-edits',
    'agy models',
    'agy --version',
    'echo "agy -p is great"',
    "grep -n 'agy -p' notes.md",
    'python -m pytest -q',
    'magy -p x',
])
def test_hook_allows(cmd):
    r = hook(cmd)
    assert r.returncode == 0, (cmd, r.stderr)


def test_hook_ignores_non_bash_and_bad_json():
    assert hook('agy -p "x"', tool="Write").returncode == 0
    assert run(HOOK, stdin="not json").returncode == 0


# ================= sync =================
@pytest.fixture
def skills(tmp_path):
    src = tmp_path / "src"
    for name in ["agentopt-token-router", "harness-consistency-guardian", "sprint-contract-auditor"]:
        d = src / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(f"---\nname: {name}\n---\n\n# T\n\nbody {name}\n", encoding="utf-8")
    (src / "caveman-mode").mkdir()
    (src / "caveman-mode" / "SKILL.md").write_text("---\nname: caveman-mode\n---\n\n# Cave\n\ntalk\n", encoding="utf-8")
    (src / "aiase-2026-orchestrator").mkdir()
    (src / "aiase-2026-orchestrator" / "SKILL.md").write_text(
        "---\nname: aiase-2026-orchestrator\n---\n\n# Orch\n\n## Purpose\nx\n", encoding="utf-8")
    (src / "aiase-2026-orchestrator" / "ref.txt").write_text("extra", encoding="utf-8")
    (src / "drawio-architecture").mkdir()
    (src / "drawio-architecture" / "SKILL.md").write_text("not mapped", encoding="utf-8")
    ov = tmp_path / "ov"
    ov.mkdir()
    (ov / "aiase-2026-orchestrator.md").write_text("> overlay line", encoding="utf-8")
    dst = tmp_path / "dst"
    (dst / "agy-delegate").mkdir(parents=True)
    (dst / "agy-delegate" / "SKILL.md").write_text("mine", encoding="utf-8")
    return src, dst, ov


def sync(src, dst, ov, *extra):
    return run(SYNC, "--src", str(src), "--dst", str(dst), "--overlays", str(ov), *extra)


def test_sync_writes_transformed(skills):
    src, dst, ov = skills
    r = sync(src, dst, ov)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "[SYNC] caveman updated" in r.stdout
    cav = (dst / "caveman" / "SKILL.md").read_text(encoding="utf-8")
    assert cav == "---\nname: caveman\n---\n\n# Cave\n\ntalk\n"
    orch = (dst / "aiase-2026-orchestrator" / "SKILL.md").read_text(encoding="utf-8")
    assert orch == "---\nname: aiase-2026-orchestrator\n---\n\n# Orch\n\n> overlay line\n\n## Purpose\nx\n"
    assert (dst / "aiase-2026-orchestrator" / "ref.txt").read_text(encoding="utf-8") == "extra"
    assert not (dst / "drawio-architecture").exists()
    assert not (dst / "caveman-mode").exists()
    assert (dst / "agy-delegate" / "SKILL.md").read_text(encoding="utf-8") == "mine"


def test_sync_idempotent_and_check(skills):
    src, dst, ov = skills
    assert sync(src, dst, ov, "--check").returncode == 1  # dst empty -> drift
    sync(src, dst, ov)
    r = sync(src, dst, ov)
    assert r.returncode == 0 and "[SYNC]" not in r.stdout.replace("[SYNC-OK]", "")
    r = sync(src, dst, ov, "--check")
    assert r.returncode == 0 and "[SYNC-OK]" in r.stdout


def test_sync_check_detects_drift_without_writing(skills):
    src, dst, ov = skills
    sync(src, dst, ov)
    p = dst / "sprint-contract-auditor" / "SKILL.md"
    p.write_text("hand edited", encoding="utf-8")
    r = sync(src, dst, ov, "--check")
    assert r.returncode == 1 and "[DRIFT] sprint-contract-auditor" in r.stdout
    assert p.read_text(encoding="utf-8") == "hand edited"


def test_sync_crlf_source_normalised(skills):
    src, dst, ov = skills
    (src / "agentopt-token-router" / "SKILL.md").write_bytes(b"---\r\nname: agentopt-token-router\r\n---\r\n\r\n# T\r\n")
    sync(src, dst, ov)
    assert b"\r" not in (dst / "agentopt-token-router" / "SKILL.md").read_bytes()


def test_sync_missing_source(skills):
    src, dst, ov = skills
    import shutil
    shutil.rmtree(src / "caveman-mode")
    r = sync(src, dst, ov)
    assert r.returncode == 2 and "missing source: caveman-mode" in r.stdout


def test_sync_reproduces_current_claude_orchestrator():
    """Real A02 sources + real overlay must reproduce today's hand-maintained Claude copy exactly."""
    real = Path.home() / ".claude" / "skills" / "aiase-2026-orchestrator" / "SKILL.md"
    if not real.exists():
        pytest.skip("no ~/.claude copy")
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        r = run(SYNC, "--dst", d)
        assert r.returncode == 0, r.stdout + r.stderr
        got = (Path(d) / "aiase-2026-orchestrator" / "SKILL.md").read_bytes().replace(b"\r\n", b"\n")
    assert got == real.read_bytes().replace(b"\r\n", b"\n")


# ================= review round 1 additions =================
def test_guard_rejects_protect_outside_root(proj):
    marker = proj / "src" / "ran.txt"
    r = run(GUARD, "--root", str(proj), "--protect", "../outside", "--",
            PY, "-c", f"open(r'{marker}','w').write('x')")
    assert r.returncode == 2 and "[GUARD-ERROR]" in r.stdout
    assert not marker.exists()  # command must not run


def test_guard_restores_when_command_crashes(proj):
    r = guard(proj, "open('tests/test_a.py','w').write('x'); raise SystemExit(1)")
    assert r.returncode == 3
    assert (proj / "tests" / "test_a.py").read_text(encoding="utf-8") == "assert 1\n"


@pytest.mark.parametrize("cmd", [
    'FOO=1 agy -p "x"',
    '/c/Users/user/AppData/Local/agy/bin/agy.exe -p "x"',
    'C:/Users/user/AppData/Local/agy/bin/agy -p "x"',
    'echo hi\nagy -p "x"',
    'bash -c "agy -p x --mode accept-edits"',
    "powershell -Command 'agy -p x'",
    'agy -p "x" --mode accept-edits; echo --mode plan',
    'agy -p "x"; python agy_guard.py --help',
])
def test_hook_blocks_bypasses(cmd):
    r = hook(cmd)
    assert r.returncode == 2, cmd
    assert "agy_guard.py" in r.stderr


@pytest.mark.parametrize("cmd", [
    'C:/x/agy.exe -p "review" --mode plan',
    'bash -c "agy models"',
    'echo ok\npython -m pytest -q',
])
def test_hook_allows_round1(cmd):
    assert hook(cmd).returncode == 0, cmd


def test_hook_prompt_mentioning_guard_still_blocked():
    assert hook('agy -p "please use agy_guard.py later" --mode accept-edits').returncode == 2


def test_hook_quoted_guard_path_allowed():
    assert hook('cd /c/p && python "C:/a b/scripts/agy_guard.py" --root . -- agy -p "x; y" --mode accept-edits').returncode == 0
