"""Black-box acceptance tests for install.py (Sprint S2a).

Only invokes install.py via subprocess with --home and --local-dir pointing to
isolated tmp_path directories. Never imports implementation modules.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INSTALLER = REPO / "install.py"
FIXTURES = REPO / "tests" / "fixtures" / "installer"

BEGIN_MARKER = "<!-- aiase-harness:begin -->"
END_MARKER = "<!-- aiase-harness:end -->"

EXPECTED_SKILL_TARGETS = {
    "agentopt-token-router": "agentopt-token-router",
    "aiase-2026-orchestrator": "aiase-2026-orchestrator",
    "caveman-mode": "caveman",
    "harness-consistency-guardian": "harness-consistency-guardian",
    "sprint-contract-auditor": "sprint-contract-auditor",
    "agy-delegate": "agy-delegate",
    "drawio-architecture": "drawio-architecture",
    "grill-me": "grill-me",
}


def _tree_hash(root: Path) -> list[tuple[str, str]]:
    """Return sorted (posix_relpath, sha256) for all files under root."""
    entries: list[tuple[str, str]] = []
    if not root.exists():
        return entries
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            entries.append((rel, digest))
    entries.sort()
    return entries


def _copy_fixture_home(tmp_path: Path, name: str = "home") -> Path:
    dst = tmp_path / name
    shutil.copytree(FIXTURES / "home", dst)
    return dst


def _copy_fixture_local(tmp_path: Path, name: str = "local") -> Path:
    dst = tmp_path / name
    shutil.copytree(FIXTURES / "local", dst)
    return dst


def _empty_home(tmp_path: Path, *, claude: bool = True, agy: bool = True) -> Path:
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    if claude:
        (home / ".claude").mkdir()
    if agy:
        (home / ".gemini").mkdir()
    return home


def _run_installer(
    args: list[str],
    *,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    assert INSTALLER.is_file(), f"Missing installer entrypoint: {INSTALLER}"
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(INSTALLER), *args],
        cwd=str(REPO),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )


def _norm(text: str) -> str:
    """Normalise line endings (repo files may be checked out as CRLF on Windows)."""
    return text.replace("\r\n", "\n")


def _substitute_runtime_home(obj: object, runtime_home_posix: str) -> object:
    if isinstance(obj, str):
        return obj.replace("{{RUNTIME_HOME}}", runtime_home_posix)
    if isinstance(obj, list):
        return [_substitute_runtime_home(item, runtime_home_posix) for item in obj]
    if isinstance(obj, dict):
        return {k: _substitute_runtime_home(v, runtime_home_posix) for k, v in obj.items()}
    return obj


def _load_fragment(runtime_posix: str) -> dict:
    raw = json.loads((REPO / "adapters" / "claude-code" / "settings.fragment.json").read_text(encoding="utf-8"))
    obj = _substitute_runtime_home(raw, runtime_posix)
    assert isinstance(obj, dict)
    return obj


def _load_hooks_template(runtime_posix: str) -> dict:
    raw = json.loads((REPO / "adapters" / "antigravity" / "hooks.template.json").read_text(encoding="utf-8"))
    obj = _substitute_runtime_home(raw, runtime_posix)
    assert isinstance(obj, dict)
    return obj


def _assert_managed_settings_and_hooks(settings: dict, hooks: dict, runtime_posix: str) -> dict:
    fragment = _load_fragment(runtime_posix)
    for allow_item in fragment["permissions"]["allow"]:
        assert settings["permissions"]["allow"].count(allow_item) == 1
    for deny_item in fragment["permissions"]["deny"]:
        assert settings["permissions"]["deny"].count(deny_item) == 1

    pre_tool_use = settings["hooks"]["PreToolUse"]
    for expected_entry in fragment["hooks"]["PreToolUse"]:
        matches = [entry for entry in pre_tool_use if entry == expected_entry]
        assert len(matches) == 1, f"Expected exact hook entry once: {expected_entry}"

    hooks_tpl = _load_hooks_template(runtime_posix)
    for group_name, expected_group in hooks_tpl.items():
        assert hooks.get(group_name) == expected_group
    return fragment


def _extract_commands(pre_tool_use: list[dict]) -> list[str]:
    cmds: list[str] = []
    for entry in pre_tool_use:
        for hook in entry.get("hooks", []):
            cmd = hook.get("command")
            if isinstance(cmd, str):
                cmds.append(cmd)
    return cmds


def test_c02_clean_install(tmp_path: Path) -> None:
    home = _empty_home(tmp_path, claude=True, agy=True)
    local_dir = _copy_fixture_local(tmp_path)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr

    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert "[claude] installed" in lines
    assert "[agy] installed" in lines
    assert lines[-1].startswith("[SUMMARY] ") and lines[-1].endswith(" changes")
    n_changes = int(lines[-1].split()[1])
    assert n_changes > 0

    runtime_home = home / ".aiase-harness"
    runtime_posix = runtime_home.as_posix()
    assert runtime_home.is_dir()
    assert (runtime_home / "manifest.json").is_file()

    # Runtime guards and scripts exist
    for guard_name in ("realdata_guard.py", "readonly_guard.py", "claude_hook_agy_gate.py", "sensitive_workspaces.json"):
        assert (runtime_home / "guards" / guard_name).is_file()
    for script_name in ("agy_guard.py", "harness_check.py"):
        assert (runtime_home / "scripts" / script_name).is_file()

    # C.4: runtime home must not contain last_payload.json or __pycache__/
    assert not list(runtime_home.rglob("last_payload.json"))
    assert not list(runtime_home.rglob("__pycache__"))

    # Claude CLAUDE.md managed block
    claude_md = (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    assert BEGIN_MARKER in claude_md and END_MARKER in claude_md
    expected_claude_rules = _norm(str(_substitute_runtime_home((REPO / "core" / "rules" / "CLAUDE.global.md").read_text(encoding="utf-8"), runtime_posix))).strip()
    assert expected_claude_rules in _norm(claude_md)

    # Claude settings.json
    settings_raw = (home / ".claude" / "settings.json").read_text(encoding="utf-8")
    assert "{{RUNTIME_HOME}}" not in settings_raw
    settings = json.loads(settings_raw)

    # agy GEMINI.md and hooks.json
    gemini_md = (home / ".gemini" / "GEMINI.md").read_text(encoding="utf-8")
    assert BEGIN_MARKER in gemini_md and END_MARKER in gemini_md
    expected_agents = _norm(str(_substitute_runtime_home((REPO / "core" / "rules" / "AGENTS.md").read_text(encoding="utf-8"), runtime_posix))).strip()
    assert expected_agents in _norm(gemini_md)

    hooks_raw = (home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8")
    assert "{{RUNTIME_HOME}}" not in hooks_raw
    hooks = json.loads(hooks_raw)

    fragment = _assert_managed_settings_and_hooks(settings, hooks, runtime_posix)
    for env_k, env_v in fragment["env"].items():
        assert settings["env"][env_k] == env_v

    # Claude skills (SKILL_MAP + unmapped original names + overlay)
    skills_dir = home / ".claude" / "skills"
    for target_name in EXPECTED_SKILL_TARGETS.values():
        skill_md = skills_dir / target_name / "SKILL.md"
        assert skill_md.is_file(), f"Missing skill: {target_name}"
    caveman_md = (skills_dir / "caveman" / "SKILL.md").read_text(encoding="utf-8")
    assert "name: caveman" in caveman_md
    orch_md = (skills_dir / "aiase-2026-orchestrator" / "SKILL.md").read_text(encoding="utf-8")
    overlay_text = _norm((REPO / "adapters" / "claude-code" / "overlays" / "aiase-2026-orchestrator.md").read_text(encoding="utf-8")).strip()
    assert overlay_text in _norm(orch_md)


def test_c03_idempotent_reinstall(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)

    first = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert first.returncode == 0, first.stdout + first.stderr
    snapshot_after_first = _tree_hash(home)

    second = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert second.returncode == 0, second.stdout + second.stderr
    lines = [line.strip() for line in second.stdout.splitlines() if line.strip()]
    assert lines[-1] == "[SUMMARY] 0 changes"

    snapshot_after_second = _tree_hash(home)
    assert snapshot_after_second == snapshot_after_first


def test_c04_preserves_user_content_and_order(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    runtime_posix = (home / ".aiase-harness").as_posix()

    orig_hooks = json.loads((home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
    expected_user_group = orig_hooks["custom-user-guard"]

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr

    settings = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert settings.get("agentPushNotifEnabled") is True

    user_allows = ["Bash(git status)", "Bash(pytest *)"]
    preserved_allows = [item for item in settings["permissions"]["allow"] if item in user_allows]
    assert preserved_allows == user_allows

    cmds = _extract_commands(settings["hooks"]["PreToolUse"])
    user_cmds = [
        'python "~/.claude/hooks/custom_lint.py"',
        'python "~/.claude/hooks/custom_format.py"',
    ]
    preserved_cmds = [c for c in cmds if c in user_cmds]
    assert preserved_cmds == user_cmds

    hooks = json.loads((home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
    assert hooks["custom-user-guard"] == expected_user_group

    fragment = _assert_managed_settings_and_hooks(settings, hooks, runtime_posix)

    # F.8: conflicting env key keeps existing value and emits warning; others added
    assert settings["env"]["DISABLE_TELEMETRY"] == "0"
    combined = proc.stdout + proc.stderr
    assert "[WARN] env DISABLE_TELEMETRY kept existing value" in combined
    for env_k, env_v in fragment["env"].items():
        if env_k != "DISABLE_TELEMETRY":
            assert settings["env"][env_k] == env_v


def test_c05_legacy_hook_paths_migrated(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    runtime_posix = (home / ".aiase-harness").as_posix()

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr

    settings = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    allows = settings["permissions"]["allow"]
    assert not any("A02_aiase-harness" in a for a in allows)

    cmds = _extract_commands(settings["hooks"]["PreToolUse"])
    assert not any("A02_aiase-harness" in c for c in cmds)
    assert not any("~/.claude/hooks/realdata_guard.py" in c for c in cmds)

    hooks = json.loads((home / ".gemini" / "config" / "hooks.json").read_text(encoding="utf-8"))
    agy_cmds = _extract_commands(hooks["realdata-guard"]["PreToolUse"])
    assert not any("~/.gemini/config/hooks/" in c for c in agy_cmds)

    _assert_managed_settings_and_hooks(settings, hooks, runtime_posix)


import pytest  # noqa: E402  (added by Planner after real-config dry run)


@pytest.mark.parametrize("style", ["posix", "native"])
def test_c05_absolute_legacy_hook_path_migrated(tmp_path: Path, style: str) -> None:
    """Real configs store the legacy guard as an absolute path, not '~/...'."""
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    runtime_posix = (home / ".aiase-harness").as_posix()
    legacy = home / ".claude" / "hooks" / "realdata_guard.py"
    legacy_str = legacy.as_posix() if style == "posix" else str(legacy)

    settings_path = home / ".claude" / "settings.json"
    raw = settings_path.read_text(encoding="utf-8")
    assert "~/.claude/hooks/realdata_guard.py" in raw
    settings_path.write_text(
        raw.replace("~/.claude/hooks/realdata_guard.py", legacy_str.replace("\\", "\\\\")),
        encoding="utf-8",
        newline="\n",
    )

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr

    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    cmds = _extract_commands(settings["hooks"]["PreToolUse"])
    norm_cmds = [c.replace("\\", "/").lower() for c in cmds]
    assert not any("/.claude/hooks/realdata_guard.py" in c for c in norm_cmds), cmds
    realdata = [c for c in cmds if c.endswith(f'{runtime_posix}/guards/realdata_guard.py"')]
    assert len(realdata) == 1, cmds


def test_c05_legacy_migration_keeps_user_hook_in_same_entry(tmp_path: Path) -> None:
    """A legacy guard sharing a matcher entry with a user hook must not take the user hook with it."""
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    settings_path = home / ".claude" / "settings.json"
    settings = json.loads(settings_path.read_text(encoding="utf-8"))
    user_hook = {"type": "command", "command": 'python "~/.claude/hooks/my_shared_entry_hook.py"', "timeout": 5}
    settings["hooks"]["PreToolUse"].append({
        "matcher": "SharedEntryProbe",
        "hooks": [
            {"type": "command", "command": 'python -X utf8 -I "~/.claude/hooks/realdata_guard.py"', "timeout": 10},
            user_hook,
        ],
    })
    settings_path.write_text(json.dumps(settings, indent=2), encoding="utf-8", newline="\n")

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr

    after = json.loads(settings_path.read_text(encoding="utf-8"))
    all_hooks = [h for e in after["hooks"]["PreToolUse"] for h in e.get("hooks", [])]
    assert all_hooks.count(user_hook) == 1
    edit_entries = [e for e in after["hooks"]["PreToolUse"] if e.get("matcher") == "SharedEntryProbe"]
    assert len(edit_entries) == 1 and edit_entries[0]["hooks"] == [user_hook]


def test_c06_dry_run_makes_no_changes(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--dry-run"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert "[claude] would install" in lines
    assert "[agy] would install" in lines

    plan_indices = [i for i, line in enumerate(lines) if line.startswith("[PLAN] ")]
    assert len(plan_indices) == 1, proc.stdout
    plan_idx = plan_indices[0]
    plan_parts = lines[plan_idx].split()
    assert len(plan_parts) == 3 and plan_parts[2] == "actions"
    assert int(plan_parts[1]) >= 2

    summary_idx = len(lines) - 1
    assert lines[summary_idx].startswith("[SUMMARY] ") and lines[summary_idx].endswith(" changes")
    assert int(lines[summary_idx].split()[1]) > 0
    assert plan_idx < summary_idx

    after = _tree_hash(home)
    assert after == before


def test_c07_uninstall_restores_preinstall_state(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)

    install_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert install_proc.returncode == 0, install_proc.stdout + install_proc.stderr
    assert (home / ".aiase-harness").is_dir()

    uninstall_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert uninstall_proc.returncode == 0, uninstall_proc.stdout + uninstall_proc.stderr

    assert not (home / ".aiase-harness").exists()
    after = _tree_hash(home)
    assert after == before


def test_c07_uninstall_deletes_newly_created_files(tmp_path: Path) -> None:
    home = _empty_home(tmp_path, claude=True, agy=True)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)
    assert before == []

    install_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert install_proc.returncode == 0, install_proc.stdout + install_proc.stderr
    assert (home / ".claude" / "CLAUDE.md").is_file()
    assert (home / ".claude" / "settings.json").is_file()
    assert (home / ".gemini" / "GEMINI.md").is_file()
    assert (home / ".gemini" / "config" / "hooks.json").is_file()

    uninstall_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert uninstall_proc.returncode == 0, uninstall_proc.stdout + uninstall_proc.stderr

    assert not (home / ".aiase-harness").exists()
    assert not (home / ".claude" / "CLAUDE.md").exists()
    assert not (home / ".claude" / "settings.json").exists()
    assert not (home / ".gemini" / "GEMINI.md").exists()
    assert not (home / ".gemini" / "config" / "hooks.json").exists()
    assert _tree_hash(home) == before


def test_c08_rollback_on_failure_at_first_action(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)

    proc = _run_installer(
        ["--home", str(home), "--local-dir", str(local_dir), "--yes"],
        env_extra={"AIASE_HARNESS_FAIL_AT": "1"},
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert "[ROLLBACK] 0 actions reverted" in lines
    assert _tree_hash(home) == before


def test_c08_rollback_on_failure_near_end(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)

    plan = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--dry-run"])
    assert plan.returncode == 0, plan.stdout + plan.stderr
    plan_lines = [line.strip() for line in plan.stdout.splitlines() if line.strip().startswith("[PLAN] ")]
    assert len(plan_lines) == 1, plan.stdout
    total_actions = int(plan_lines[0].split()[1])
    assert total_actions >= 2
    assert _tree_hash(home) == before

    proc = _run_installer(
        ["--home", str(home), "--local-dir", str(local_dir), "--yes"],
        env_extra={"AIASE_HARNESS_FAIL_AT": str(total_actions)},
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert f"[ROLLBACK] {total_actions - 1} actions reverted" in lines
    assert _tree_hash(home) == before


def test_c08_fail_at_beyond_total_installs_normally(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)

    plan = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--dry-run"])
    assert plan.returncode == 0, plan.stdout + plan.stderr
    plan_lines = [line.strip() for line in plan.stdout.splitlines() if line.strip().startswith("[PLAN] ")]
    assert len(plan_lines) == 1, plan.stdout
    total_actions = int(plan_lines[0].split()[1])

    ref_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert ref_proc.returncode == 0, ref_proc.stdout + ref_proc.stderr
    expected_tree = _tree_hash(home)

    shutil.rmtree(home)
    home = _copy_fixture_home(tmp_path)

    proc = _run_installer(
        ["--home", str(home), "--local-dir", str(local_dir), "--yes"],
        env_extra={"AIASE_HARNESS_FAIL_AT": str(total_actions + 1)},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert "[claude] installed" in lines
    assert "[agy] installed" in lines
    assert _tree_hash(home) == expected_tree


def test_c09_undetected_agent_skipped(tmp_path: Path) -> None:
    home = _empty_home(tmp_path, claude=True, agy=False)
    local_dir = _copy_fixture_local(tmp_path)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    assert "[claude] installed" in lines
    assert "[agy] skipped (not detected)" in lines
    assert not (home / ".gemini").exists()


def test_c11_sensitive_workspaces_copied(tmp_path: Path) -> None:
    home = _empty_home(tmp_path, claude=True, agy=True)
    local_dir = _copy_fixture_local(tmp_path)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    src_bytes = (local_dir / "sensitive_workspaces.json").read_bytes()
    dst_file = home / ".aiase-harness" / "guards" / "sensitive_workspaces.json"
    assert dst_file.is_file()
    assert dst_file.read_bytes() == src_bytes


def test_c11_missing_sensitive_workspaces_warns(tmp_path: Path) -> None:
    home = _empty_home(tmp_path, claude=True, agy=True)
    empty_local = tmp_path / "empty_local"
    empty_local.mkdir()

    proc = _run_installer(["--home", str(home), "--local-dir", str(empty_local), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    combined = proc.stdout + proc.stderr
    assert "[WARN] sensitive_workspaces.json not found in local dir; readonly_guard will have no sensitive projects" in combined
    assert not (home / ".aiase-harness" / "guards" / "sensitive_workspaces.json").exists()


def test_c12_non_interactive_without_yes_exits_2(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir)])
    assert proc.returncode == 2
    combined = proc.stdout + proc.stderr
    assert "[ERROR] use --yes for non-interactive install" in combined
    assert _tree_hash(home) == before


def test_c13_unknown_agent_exits_2(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--agents", "foo", "--yes"])
    assert proc.returncode == 2
    assert _tree_hash(home) == before


def test_c13_unknown_pack_exits_2(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--packs", "foo", "--yes"])
    assert proc.returncode == 2
    assert _tree_hash(home) == before


def test_c13_clinical_pack_warns(tmp_path: Path) -> None:
    home = _empty_home(tmp_path, claude=True, agy=True)
    local_dir = _copy_fixture_local(tmp_path)

    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--packs", "clinical", "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    combined = proc.stdout + proc.stderr
    assert CLINICAL_PACK_WARN in combined


def test_c14_claude_md_unmanaged_text_preserved(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    claude_md_path = home / ".claude" / "CLAUDE.md"
    original_bytes = claude_md_path.read_bytes()

    install_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert install_proc.returncode == 0, install_proc.stdout + install_proc.stderr

    installed_bytes = claude_md_path.read_bytes()
    begin_b = BEGIN_MARKER.encode("utf-8")
    end_b = END_MARKER.encode("utf-8")
    begin_idx = installed_bytes.index(begin_b)
    end_idx = installed_bytes.index(end_b) + len(end_b)
    prefix = installed_bytes[:begin_idx]
    suffix = installed_bytes[end_idx:]
    assert prefix.replace(b"\r\n", b"\n").rstrip(b"\n") == original_bytes.replace(b"\r\n", b"\n").rstrip(b"\n")
    assert suffix.strip(b"\r\n") == b""

    uninstall_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert uninstall_proc.returncode == 0, uninstall_proc.stdout + uninstall_proc.stderr
    assert claude_md_path.read_bytes() == original_bytes


def test_c14_claude_md_no_trailing_newline_preserved(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    claude_md_path = home / ".claude" / "CLAUDE.md"
    original_bytes = b"# My Local Rules\nKeep this line"
    claude_md_path.write_bytes(original_bytes)

    install_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert install_proc.returncode == 0, install_proc.stdout + install_proc.stderr

    installed_bytes = claude_md_path.read_bytes()
    begin_b = BEGIN_MARKER.encode("utf-8")
    end_b = END_MARKER.encode("utf-8")
    begin_idx = installed_bytes.index(begin_b)
    end_idx = installed_bytes.index(end_b) + len(end_b)
    assert installed_bytes[:begin_idx] == original_bytes + b"\n"
    assert installed_bytes[end_idx:].strip(b"\n") == b""

    uninstall_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert uninstall_proc.returncode == 0, uninstall_proc.stdout + uninstall_proc.stderr
    assert claude_md_path.read_bytes() == original_bytes


@pytest.mark.parametrize("newline", [b"\n", b"\r\n"])
def test_c14_claude_md_identical_legacy_rules_not_duplicated(tmp_path: Path, newline: bytes) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    claude_md_path = home / ".claude" / "CLAUDE.md"
    runtime_posix = (home / ".aiase-harness").resolve().as_posix()
    rules_text = (REPO / "core" / "rules" / "CLAUDE.global.md").read_text(encoding="utf-8")
    rules = str(_substitute_runtime_home(rules_text, runtime_posix)).replace("\r\n", "\n").encode("utf-8")
    original_bytes = rules.replace(b"\n", newline)
    claude_md_path.write_bytes(original_bytes)

    install_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert install_proc.returncode == 0, install_proc.stdout + install_proc.stderr
    installed = claude_md_path.read_bytes()
    assert installed.count(BEGIN_MARKER.encode("utf-8")) == 1
    first_line = rules.strip().split(b"\n", 1)[0]
    assert installed.count(first_line) == 1
    assert installed.startswith(BEGIN_MARKER.encode("utf-8"))

    uninstall_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert uninstall_proc.returncode == 0, uninstall_proc.stdout + uninstall_proc.stderr
    assert claude_md_path.read_bytes() == original_bytes


def test_c15_existing_skill_backed_up_and_restored(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)

    existing_skill_dir = home / ".claude" / "skills" / "caveman"
    existing_skill_dir.mkdir(parents=True)
    custom_skill_bytes = b"---\nname: caveman\n---\n# Custom User Caveman Skill\n"
    custom_extra_bytes = b"user-specific notes\n"
    (existing_skill_dir / "SKILL.md").write_bytes(custom_skill_bytes)
    (existing_skill_dir / "notes.txt").write_bytes(custom_extra_bytes)

    install_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert install_proc.returncode == 0, install_proc.stdout + install_proc.stderr

    installed_skill = (existing_skill_dir / "SKILL.md").read_bytes()
    assert installed_skill != custom_skill_bytes
    assert b"name: caveman" in installed_skill

    uninstall_proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert uninstall_proc.returncode == 0, uninstall_proc.stdout + uninstall_proc.stderr

    assert (existing_skill_dir / "SKILL.md").read_bytes() == custom_skill_bytes
    assert (existing_skill_dir / "notes.txt").read_bytes() == custom_extra_bytes


# ---- S2c (F.13): runtime-home placeholder in copied skill / rule text ----

def test_c17_no_legacy_or_placeholder_paths_in_installed_text(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    runtime_posix = (home / ".aiase-harness").resolve().as_posix()

    targets = [home / ".claude" / "CLAUDE.md", home / ".gemini" / "GEMINI.md"]
    targets += sorted((home / ".claude" / "skills").rglob("*.md"))
    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert "{{RUNTIME_HOME}}" not in text, path
        assert "A02_aiase-harness" not in text, path

    agy_md = (home / ".claude" / "skills" / "agy-delegate" / "SKILL.md").read_text(encoding="utf-8")
    assert f'python "{runtime_posix}/scripts/agy_guard.py" -- agy -p' in agy_md
    guardian_md = (home / ".claude" / "skills" / "harness-consistency-guardian" / "SKILL.md").read_text(encoding="utf-8")
    assert f'python "{runtime_posix}/scripts/harness_check.py" .' in guardian_md
    claude_md = (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    assert f'python "{runtime_posix}/scripts/harness_check.py" .' in claude_md

    again = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert again.returncode == 0, again.stdout + again.stderr
    assert again.stdout.strip().splitlines()[-1] == "[SUMMARY] 0 changes"


def test_c17_repo_sources_use_placeholder_not_a02() -> None:
    offenders: list[str] = []
    for base in (REPO / "core" / "rules", REPO / "core" / "skills", REPO / "adapters"):
        for path in base.rglob("*.md"):
            if "A02_aiase-harness" in path.read_text(encoding="utf-8"):
                offenders.append(path.relative_to(REPO).as_posix())
    assert offenders == []


# ---- S2d (F.14): Antigravity plugin with skills ----

CLINICAL_PACK_WARN = "[WARN] pack 'clinical': only skills and rules are installed; data_gateway not implemented"
AGY_CORE_SKILLS = {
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
AGY_CLINICAL_SKILLS = {"timeseries-clinical-stats", "timeseries-xai-guidance"}


def _agy_plugin(home: Path) -> Path:
    return home / ".gemini" / "config" / "plugins" / "aiase-harness"


def _assert_skill_copies(plugin: Path, names: set[str], src_root: Path, runtime_posix: str) -> None:
    for name in names:
        src_dir = src_root / name
        for src_file in src_dir.rglob("*"):
            if not src_file.is_file() or "__pycache__" in src_file.parts:
                continue
            rel = src_file.relative_to(src_dir)
            dst_file = plugin / "skills" / name / rel
            assert dst_file.is_file(), dst_file
            if src_file.suffix == ".md":
                expected = str(_substitute_runtime_home(src_file.read_text(encoding="utf-8"), runtime_posix))
                assert _norm(dst_file.read_text(encoding="utf-8")) == _norm(expected), dst_file


def test_c18_agy_plugin_installed_with_core_skills(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    before = _tree_hash(home)
    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    runtime_posix = (home / ".aiase-harness").resolve().as_posix()

    plugin = _agy_plugin(home)
    manifest = json.loads((plugin / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "aiase-harness"
    installed = {d.name for d in (plugin / "skills").iterdir() if d.is_dir()}
    assert installed == AGY_CORE_SKILLS
    _assert_skill_copies(plugin, AGY_CORE_SKILLS, REPO / "core" / "skills", runtime_posix)
    assert not (plugin / "rules").exists()
    for f in plugin.rglob("*"):
        if f.is_file():
            text = f.read_bytes()
            assert b"{{RUNTIME_HOME}}" not in text and b"A02_aiase-harness" not in text, f

    again = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes"])
    assert again.stdout.strip().splitlines()[-1] == "[SUMMARY] 0 changes"

    un = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert un.returncode == 0, un.stdout + un.stderr
    assert not plugin.exists()
    assert _tree_hash(home) == before


def test_c18_agy_plugin_clinical_pack(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--packs", "clinical", "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert CLINICAL_PACK_WARN in proc.stdout + proc.stderr
    runtime_posix = (home / ".aiase-harness").resolve().as_posix()

    plugin = _agy_plugin(home)
    installed = {d.name for d in (plugin / "skills").iterdir() if d.is_dir()}
    assert installed == AGY_CORE_SKILLS | AGY_CLINICAL_SKILLS
    _assert_skill_copies(plugin, AGY_CLINICAL_SKILLS, REPO / "packs" / "clinical" / "skills", runtime_posix)
    rule = plugin / "rules" / "EHR_PROCESSING.md"
    assert _norm(rule.read_text(encoding="utf-8")) == _norm(
        (REPO / "packs" / "clinical" / "rules" / "EHR_PROCESSING.md").read_text(encoding="utf-8")
    )
    # S4 supersedes S2d here: Claude also receives pack skills (see S3_adapters_contract.md).


def test_c18_agy_plugin_skipped_when_agent_not_selected(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--agents", "claude", "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert not _agy_plugin(home).exists()


def test_c18_other_plugins_untouched(tmp_path: Path) -> None:
    home = _copy_fixture_home(tmp_path)
    local_dir = _copy_fixture_local(tmp_path)
    other = home / ".gemini" / "config" / "plugins" / "A09_user_plugin"
    other.mkdir(parents=True)
    (other / "plugin.json").write_bytes(b'{"name": "mine"}\n')
    proc = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--packs", "clinical", "--yes"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    un = _run_installer(["--home", str(home), "--local-dir", str(local_dir), "--yes", "--uninstall"])
    assert un.returncode == 0, un.stdout + un.stderr
    assert (other / "plugin.json").read_bytes() == b'{"name": "mine"}\n'
