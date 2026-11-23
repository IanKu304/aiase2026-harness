"""Acceptance tests for harness_check.py v2 (see docs/exec-plans/harness_check_v2_contract.md).
Owned by the Evaluator. Generator must not modify this file."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "core" / "scripts" / "harness_check.py"
PLUGIN_ROOT = SCRIPT.parents[2]


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(root), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def write(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(text), encoding="utf-8")
    return p


def task(tid: str, deps=None, stage=1, status="pending", blocker=True, frozen=False, h="") -> dict:
    return {
        "id": tid, "stage": stage, "depends_on": deps or [], "status": status,
        "evaluation_criteria": {
            "version": 1, "frozen": frozen, "criteria_hash": h,
            "hard_checks": [{"id": f"{tid}-C01", "severity": "blocker" if blocker else "minor",
                             "check": {"type": "file_exists", "target": "x"}}],
        },
    }


def fl(root: Path, tasks: list, name="feature_list.json") -> None:
    if name.endswith(".json"):
        (root / name).write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
    else:
        import yaml
        (root / name).write_text(yaml.safe_dump({"tasks": tasks}), encoding="utf-8")


def assert_pass(r):
    assert r.returncode == 0, r.stdout + r.stderr
    assert "[HARNESS-PASS]" in r.stdout


def assert_fail(r, *needles):
    assert r.returncode == 1, r.stdout + r.stderr
    assert "[HARNESS-FAIL]" in r.stdout
    for n in needles:
        assert n in r.stdout, f"missing {n!r} in:\n{r.stdout}"


# ---------- baseline ----------
def test_empty_dir_passes(tmp_path):
    assert_pass(run(tmp_path))


def test_plugin_itself_passes():
    assert_pass(run(PLUGIN_ROOT))


# ---------- C1 ----------
def test_agents_md_too_long(tmp_path):
    (tmp_path / "AGENTS.md").write_text("x\n" * 251, encoding="utf-8")
    assert_fail(run(tmp_path), "AGENTS.md")


# ---------- C2 ----------
def test_nested_table_mismatch_detected(tmp_path):
    write(tmp_path / "docs/design-docs/arch.md", """\
        | a | b |
        |---|---|
        | 1 | 2 | 3 |
        """)
    assert_fail(run(tmp_path), "docs/design-docs/arch.md:3", "column")


def test_good_tables_and_code_pipes_pass(tmp_path):
    write(tmp_path / "docs/a/b.md", """\
        | a | b |
        |---|---|
        | `x|y` | 2 |

        | c |
        |---|
        | 1 |
        """)
    assert_pass(run(tmp_path))


def test_dot_and_node_modules_ignored(tmp_path):
    bad = "| a | b |\n|---|---|\n| 1 |\n"
    write(tmp_path / ".hidden/x.md", bad)
    write(tmp_path / "node_modules/pkg/x.md", bad)
    assert_pass(run(tmp_path))


# ---------- C3 ----------
def test_good_feature_list_yaml(tmp_path):
    fl(tmp_path, [task("t1"), task("t2", ["t1"], stage=2, status="passed")], "feature_list.yml")
    assert_pass(run(tmp_path))


def test_broken_yaml(tmp_path):
    (tmp_path / "feature_list.yml").write_text("tasks:\n  - id: x\n    status: [unclosed\n", encoding="utf-8")
    assert_fail(run(tmp_path), "feature_list.yml", "parse")


def test_missing_tasks_key(tmp_path):
    (tmp_path / "feature_list.json").write_text('{"foo": 1}', encoding="utf-8")
    assert_fail(run(tmp_path), "tasks")


@pytest.mark.parametrize("tasks,needles", [
    ([task("t1"), task("t1")], ["t1", "duplicate"]),
    ([task("t1", stage=5)], ["t1", "stage"]),
    ([task("t1", status="done")], ["t1", "status"]),
    ([task("t1", ["ghost"])], ["t1", "unknown dependency", "ghost"]),
    ([task("a", ["b"]), task("b", ["a"])], ["cycle"]),
    ([task("t1", blocker=False)], ["t1", "blocker"]),
])
def test_bad_feature_list(tmp_path, tasks, needles):
    fl(tmp_path, tasks, "feature_list.yml")
    assert_fail(run(tmp_path), *needles)


# ---------- C4 criteria_hash ----------
def _hash(root: Path, tid: str) -> str:
    r = run(root, "--hash", tid)
    assert r.returncode == 0, r.stdout + r.stderr
    h = r.stdout.strip().splitlines()[-1].strip()
    assert len(h) == 64 and all(c in "0123456789abcdef" for c in h), h
    return h


def test_hash_properties(tmp_path):
    write(tmp_path / "tests/test_a.py", "def test_a():\n    assert 1\n")
    fl(tmp_path, [task("t1")], "feature_list.yml")
    h1 = _hash(tmp_path, "t1")
    assert _hash(tmp_path, "t1") == h1  # deterministic
    write(tmp_path / "tests/_added/test_extra.py", "x = 1\n")
    assert _hash(tmp_path, "t1") == h1  # _added excluded
    (tmp_path / "tests/test_a.py").write_bytes(b"def test_a():\r\n    assert 1\r\n")
    assert _hash(tmp_path, "t1") == h1  # CRLF normalised
    write(tmp_path / "tests/test_a.py", "def test_a():\n    assert 2\n")
    assert _hash(tmp_path, "t1") != h1  # test content matters


def test_hash_scoped_by_tests_frozen(tmp_path):
    write(tmp_path / "tests/test_a.py", "def test_a():\n    assert 1\n")
    write(tmp_path / "tests/fx/data.txt", "d\n")
    t = task("t1")
    t["tests_frozen"] = ["tests/test_a.py", "tests/fx/"]
    fl(tmp_path, [t], "feature_list.yml")
    h1 = _hash(tmp_path, "t1")
    write(tmp_path / "tests/test_later_sprint.py", "x = 1\n")
    write(tmp_path / "tests/fx2/other.txt", "o\n")
    assert _hash(tmp_path, "t1") == h1  # unrelated new tests do not churn
    write(tmp_path / "tests/fx/data.txt", "changed\n")
    assert _hash(tmp_path, "t1") != h1  # frozen dir content matters
    write(tmp_path / "tests/fx/data.txt", "d\n")
    write(tmp_path / "tests/test_a.py", "def test_a():\n    assert 2\n")
    assert _hash(tmp_path, "t1") != h1  # frozen file content matters


def test_hash_depends_on_criteria(tmp_path):
    write(tmp_path / "tests/test_a.py", "x = 1\n")
    fl(tmp_path, [task("t1")], "feature_list.yml")
    h1 = _hash(tmp_path, "t1")
    t = task("t1")
    t["evaluation_criteria"]["hard_checks"][0]["check"]["target"] = "y"
    fl(tmp_path, [t], "feature_list.yml")
    assert _hash(tmp_path, "t1") != h1


def test_hash_unknown_task_exit2(tmp_path):
    fl(tmp_path, [task("t1")], "feature_list.yml")
    assert run(tmp_path, "--hash", "nope").returncode == 2
    assert run(tmp_path, "--hash", "t1").returncode == 0


def test_hash_no_feature_list_exit2(tmp_path):
    assert run(tmp_path, "--hash", "t1").returncode == 2


def test_frozen_hash_ok_then_tamper(tmp_path):
    write(tmp_path / "tests/test_a.py", "def test_a():\n    assert 1\n")
    fl(tmp_path, [task("t1")], "feature_list.yml")
    h = _hash(tmp_path, "t1")
    fl(tmp_path, [task("t1", frozen=True, h=h)], "feature_list.yml")
    assert_pass(run(tmp_path))
    write(tmp_path / "tests/test_a.py", "def test_a():\n    assert True  # evaded\n")
    assert_fail(run(tmp_path), "t1", "criteria_hash mismatch")


def test_frozen_empty_hash_fails(tmp_path):
    fl(tmp_path, [task("t1", frozen=True, h="")], "feature_list.yml")
    assert_fail(run(tmp_path), "criteria_hash mismatch")


# ---------- C5 symlink ----------
def test_nested_symlink(tmp_path):
    target = tmp_path / "secret.txt"
    target.write_text("s", encoding="utf-8")
    (tmp_path / "outputs").mkdir()
    try:
        os.symlink(target, tmp_path / "outputs" / "leak.txt")
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation not permitted on this system")
    assert_fail(run(tmp_path), "symlink", "leak.txt")


# ---------- C6 manifest ----------
@pytest.mark.parametrize("data,needle", [
    ({"auc": "very good"}, "auc"),
    ({"auc": True}, "auc"),
    ({"model": {"f1": None}}, "f1"),
    ([1, 2], "metrics_manifest"),
])
def test_bad_manifest(tmp_path, data, needle):
    write(tmp_path / "outputs/metrics_manifest.json", json.dumps(data))
    assert_fail(run(tmp_path), needle)


def test_bad_manifest_json(tmp_path):
    write(tmp_path / "outputs/metrics_manifest.json", "{not json")
    assert_fail(run(tmp_path), "metrics_manifest")


# ---------- C7 traceability ----------
def _manifest(root: Path) -> None:
    write(root / "outputs/metrics_manifest.json",
          json.dumps({"auc": 0.91234, "model": {"f1": 0.8, "n": 1200}, "delta": -0.05}))


def test_traceable_report_passes(tmp_path):
    _manifest(tmp_path)
    write(tmp_path / "outputs/reports/final.md", """\
        AUC 0.91 and 0.912, F1 0.80, F1 pct 80.0%, delta -0.05, n=1200.
        Python 3.11 harness:ignore
        """)
    assert_pass(run(tmp_path))


def test_hallucinated_number_fails(tmp_path):
    _manifest(tmp_path)
    write(tmp_path / "outputs/report.md", "intro\nAUC = 0.93\n")
    assert_fail(run(tmp_path), "outputs/report.md:2", "untraceable", "0.93")


def test_percent_mismatch_fails(tmp_path):
    _manifest(tmp_path)
    write(tmp_path / "outputs/report.md", "F1 was 81.0%\n")
    assert_fail(run(tmp_path), "untraceable", "81.0")


# ---------- combined: the 4 probes from the analysis ----------
def test_original_four_probes_all_caught(tmp_path):
    (tmp_path / "feature_list.yml").write_text("tasks:\n  - id: x\n    status: [unclosed\n", encoding="utf-8")
    write(tmp_path / "docs/design-docs/arch.md", "| a | b |\n|---|---|\n| 1 | 2 | 3 |\n")
    write(tmp_path / "outputs/metrics_manifest.json", '{"auc": "very good"}')
    write(tmp_path / "outputs/report.md", "AUC = 0.93\n")
    r = run(tmp_path)
    assert_fail(r, "feature_list.yml", "arch.md", "auc")


# ---------- review round 1 additions ----------
def test_sentence_end_number_caught(tmp_path):
    _manifest(tmp_path)
    write(tmp_path / "outputs/report.md", "The AUC was 0.93.\n")
    assert_fail(run(tmp_path), "untraceable", "0.93")


def test_sentence_end_traceable_passes(tmp_path):
    _manifest(tmp_path)
    write(tmp_path / "outputs/report.md", "The AUC was 0.91. F1 was 0.80, n=1200.\n")
    assert_pass(run(tmp_path))


def test_non_utf8_manifest_reported_not_crash(tmp_path):
    (tmp_path / "outputs").mkdir()
    (tmp_path / "outputs/metrics_manifest.json").write_bytes(b'{"auc": "\xff\xfe"}')
    r = run(tmp_path)
    assert "Traceback" not in r.stderr, r.stderr
    assert_fail(r, "metrics_manifest")


def test_non_utf8_feature_list_reported_not_crash(tmp_path):
    (tmp_path / "feature_list.yml").write_bytes(b"tasks:\n  - id: \xff\xfe\n")
    r = run(tmp_path)
    assert "Traceback" not in r.stderr, r.stderr
    assert_fail(r, "feature_list.yml")


def test_empty_yaml_reports_parse_or_tasks(tmp_path):
    (tmp_path / "feature_list.yml").write_text("", encoding="utf-8")
    assert_fail(run(tmp_path), "feature_list.yml", "tasks")
