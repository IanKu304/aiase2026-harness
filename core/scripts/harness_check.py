#!/usr/bin/env python3
"""
harness_check.py - AIASE 2026 x deusyu Mechanical Consistency Guardian
Deterministic repository and artifact consistency checker.
Conforms to docs/exec-plans/harness_check_v2_contract.md.
"""

from __future__ import annotations

import sys
import os
import re
import json
import math
import hashlib
from pathlib import Path
from typing import Optional, Any

# Safe encoding handling for Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


class TestFileReadError(Exception):
    """Raised when a file in tests/ cannot be read."""
    def __init__(self, relpath: str, cause: Exception):
        super().__init__(f"Failed to read test file {relpath}: {cause}")
        self.relpath = relpath
        self.cause = cause


def check_c1_agents_md(root: Path) -> list[str]:
    """C1: AGENTS.md <= 250 lines."""
    errors: list[str] = []
    agents_file = root / "AGENTS.md"
    if not agents_file.is_file():
        return errors

    rel_posix = "AGENTS.md"
    try:
        content = agents_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        errors.append(f"{rel_posix} Failed to read AGENTS.md: {e}")
        return errors

    lines = content.splitlines()
    if len(lines) > 250:
        errors.append(
            f"{rel_posix} AGENTS.md has {len(lines)} lines (exceeds 250-line limit)"
        )
    return errors


def split_table_row(line: str) -> Optional[list[str]]:
    """Parse a markdown table row into trimmed cell contents, masking code spans."""
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|") and len(s) >= 2):
        return None
    # Mask inline backtick code spans so pipes within code are preserved
    masked = re.sub(r"(`+)(.*?)\1", lambda m: "X" * len(m.group(0)), s)
    # Mask escaped pipes \|
    masked = re.sub(r"\\\|", "XX", masked)
    raw_cells = masked.split("|")[1:-1]
    return [c.strip() for c in raw_cells]


def check_c2_markdown_tables(root: Path) -> list[str]:
    """C2: Recursively check all *.md tables for consistent column counts."""
    errors: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [
            d for d in dirnames
            if not d.startswith(".") and d not in ("node_modules", "__pycache__", "venv")
        ]
        for f in filenames:
            if not f.endswith(".md"):
                continue
            fp = Path(dirpath) / f
            rel_posix = fp.relative_to(root).as_posix()
            try:
                content = fp.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                errors.append(f"{rel_posix} Failed to read markdown file: {e}")
                continue

            in_code_block = False
            in_table = False
            expected_cols: Optional[int] = None

            for idx, line in enumerate(content.splitlines(), 1):
                stripped = line.strip()
                if stripped.startswith("```") or stripped.startswith("~~~"):
                    in_code_block = not in_code_block
                    in_table = False
                    expected_cols = None
                    continue
                if in_code_block:
                    continue

                cols = split_table_row(line)
                if cols is not None:
                    if not in_table:
                        in_table = True
                        expected_cols = len(cols)
                    else:
                        is_delimiter = len(cols) > 0 and all(re.match(r"^:?-+:?$", c) for c in cols)
                        if is_delimiter:
                            if len(cols) != expected_cols:
                                errors.append(
                                    f"{rel_posix}:{idx} Table column mismatch (delimiter expected {expected_cols}, got {len(cols)})"
                                )
                            continue
                        if len(cols) != expected_cols:
                            errors.append(
                                f"{rel_posix}:{idx} Table column mismatch (expected {expected_cols}, got {len(cols)})"
                            )
                else:
                    in_table = False
                    expected_cols = None
    return errors


def get_feature_lists(root: Path) -> list[Path]:
    """Return all existing feature_list candidate files in root."""
    return [
        root / name
        for name in ("feature_list.yml", "feature_list.yaml", "feature_list.json")
        if (root / name).is_file()
    ]


def check_c3_feature_list(root: Path) -> list[str]:
    """C3: Validate feature_list schema, task uniqueness, stages, statuses, deps, and cycle-free DAG."""
    errors: list[str] = []
    fl_paths = get_feature_lists(root)
    for fl_path in fl_paths:
        rel_posix = fl_path.relative_to(root).as_posix()
        try:
            content = fl_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"{rel_posix} Failed to read feature list: {e}")
            continue

        if fl_path.suffix in (".yml", ".yaml"):
            try:
                import yaml
            except ImportError:
                errors.append(f"{rel_posix} PyYAML is required but not installed (parse error)")
                continue
            try:
                data = yaml.safe_load(content)
            except Exception as e:
                errors.append(f"{rel_posix} YAML parse error: {e}")
                continue
        else:
            try:
                data = json.loads(content)
            except Exception as e:
                errors.append(f"{rel_posix} JSON parse error: {e}")
                continue

        if not isinstance(data, dict):
            errors.append(f"{rel_posix} root must be a mapping containing 'tasks' list")
            continue
        if "tasks" not in data or not isinstance(data["tasks"], list):
            errors.append(f"{rel_posix} root must contain 'tasks' list")
            continue

        tasks = data["tasks"]
        seen_ids: set[str] = set()
        task_ids: list[str] = []
        adj: dict[str, list[str]] = {}

        # First pass: collect task IDs and validate task schema
        for t in tasks:
            if not isinstance(t, dict):
                errors.append(f"{rel_posix} task element must be a mapping")
                continue
            tid = t.get("id")
            if not isinstance(tid, str) or not tid:
                errors.append(f"{rel_posix} task id must be a non-empty string")
                continue
            if tid in seen_ids:
                errors.append(f"{rel_posix} task '{tid}': duplicate task id")
            else:
                seen_ids.add(tid)
                task_ids.append(tid)

            stage = t.get("stage")
            if stage not in (1, 2, 3):
                errors.append(f"{rel_posix} task '{tid}': invalid stage {stage!r}, must be 1, 2, or 3")

            status = t.get("status")
            if status not in ("pending", "running", "passed", "blocked"):
                errors.append(
                    f"{rel_posix} task '{tid}': invalid status {status!r}, must be pending/running/passed/blocked"
                )

            ec = t.get("evaluation_criteria")
            has_blocker = False
            if isinstance(ec, dict):
                hard_checks = ec.get("hard_checks")
                if isinstance(hard_checks, list):
                    for hc in hard_checks:
                        if isinstance(hc, dict) and hc.get("severity") == "blocker":
                            has_blocker = True
                            break
            if not has_blocker:
                errors.append(
                    f"{rel_posix} task '{tid}': evaluation_criteria.hard_checks must contain at least one severity: blocker"
                )

        # Second pass: check dependencies
        for t in tasks:
            if not isinstance(t, dict):
                continue
            tid = t.get("id")
            if not isinstance(tid, str) or not tid:
                continue
            deps = t.get("depends_on", [])
            if not isinstance(deps, list):
                errors.append(f"{rel_posix} task '{tid}': depends_on must be a list")
                continue
            adj[tid] = []
            for dep in deps:
                if not isinstance(dep, str):
                    errors.append(f"{rel_posix} task '{tid}': dependency must be a string")
                    continue
                if dep not in seen_ids:
                    errors.append(f"{rel_posix} task '{tid}': unknown dependency '{dep}'")
                else:
                    adj[tid].append(dep)

        # Third pass: cycle detection (3-color DFS)
        color: dict[str, int] = {tid: 0 for tid in task_ids}
        cycle_detected = False
        for start_node in task_ids:
            if color[start_node] == 0:
                stack: list[tuple[str, Any]] = [(start_node, iter(adj.get(start_node, [])))]
                color[start_node] = 1
                path: list[str] = [start_node]
                while stack:
                    u, it = stack[-1]
                    try:
                        v = next(it)
                        if v in color:
                            if color[v] == 1:
                                cycle_path = path[path.index(v):] + [v]
                                errors.append(f"{rel_posix} dependency cycle detected: {' -> '.join(cycle_path)}")
                                cycle_detected = True
                                break
                            elif color[v] == 0:
                                color[v] = 1
                                path.append(v)
                                stack.append((v, iter(adj.get(v, []))))
                    except StopIteration:
                        color[u] = 2
                        path.pop()
                        stack.pop()
                if cycle_detected:
                    break
    return errors


def compute_criteria_hash(root: Path, task: dict[str, Any]) -> str:
    """Compute sha256 criteria_hash according to the v2 algorithm contract.

    Excludes only tests/_added/, __pycache__, and .pytest_cache.
    Raises TestFileReadError if any test file cannot be read as UTF-8.
    """
    ec = task.get("evaluation_criteria")
    if not isinstance(ec, dict):
        ec = {}
    filtered_ec = {k: v for k, v in ec.items() if k not in ("criteria_hash", "frozen")}
    canonical_json = json.dumps(filtered_ec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

    hasher = hashlib.sha256()
    hasher.update(canonical_json.encode("utf-8"))

    tests_dir = root / "tests"
    if tests_dir.is_dir():
        test_files: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(tests_dir, followlinks=False):
            cur_p = Path(dirpath)
            rel_dir = cur_p.relative_to(root).as_posix()

            # Exclusion list strictly per contract: tests/_added/, __pycache__, .pytest_cache
            dirnames[:] = [
                d for d in dirnames
                if not (
                    (rel_dir == "tests" and d == "_added")
                    or d == "__pycache__"
                    or d == ".pytest_cache"
                )
            ]
            for f in filenames:
                fp = cur_p / f
                rel_posix = fp.relative_to(root).as_posix()
                if rel_posix.startswith("tests/_added/"):
                    continue
                if "__pycache__" in fp.parts or ".pytest_cache" in fp.parts:
                    continue
                if fp.is_file():
                    test_files.append(fp)

        # Optional scope: a task listing `tests_frozen` hashes only those paths
        # (a file, or a directory prefix ending in "/"), so later sprints can
        # add new test files without invalidating already-passed tasks.
        scope = task.get("tests_frozen")
        if isinstance(scope, list) and scope:
            prefixes = [str(s).replace("\\", "/") for s in scope]
            test_files = [
                fp for fp in test_files
                if any(
                    (rel := fp.relative_to(root).as_posix()) == p or (p.endswith("/") and rel.startswith(p))
                    for p in prefixes
                )
            ]

        test_files.sort(key=lambda p: p.relative_to(root).as_posix())
        for fp in test_files:
            relpath = fp.relative_to(root).as_posix()
            try:
                content = fp.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                raise TestFileReadError(relpath, e) from e
            normalized_bytes = content.replace("\r\n", "\n").encode("utf-8")
            hasher.update(relpath.encode("utf-8") + b"\0" + normalized_bytes + b"\0")

    return hasher.hexdigest().lower()


def check_c4_criteria_hash(root: Path) -> list[str]:
    """C4: Verify criteria_hash matches recomputed hash when evaluation_criteria.frozen is True."""
    errors: list[str] = []
    fl_paths = get_feature_lists(root)
    for fl_path in fl_paths:
        rel_posix = fl_path.relative_to(root).as_posix()
        try:
            content = fl_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"{rel_posix} Failed to read feature list: {e}")
            continue

        if fl_path.suffix in (".yml", ".yaml"):
            try:
                import yaml
            except ImportError:
                errors.append(f"{rel_posix} PyYAML is required but not installed (parse error)")
                continue
            try:
                data = yaml.safe_load(content)
            except Exception as e:
                errors.append(f"{rel_posix} YAML parse error: {e}")
                continue
        else:
            try:
                data = json.loads(content)
            except Exception as e:
                errors.append(f"{rel_posix} JSON parse error: {e}")
                continue

        if not isinstance(data, dict):
            continue
        tasks = data.get("tasks")
        if not isinstance(tasks, list):
            continue

        for t in tasks:
            if not isinstance(t, dict):
                continue
            tid = t.get("id", "unknown")
            ec = t.get("evaluation_criteria")
            if isinstance(ec, dict) and ec.get("frozen") is True:
                expected_hash = ec.get("criteria_hash", "")
                try:
                    computed_hash = compute_criteria_hash(root, t)
                except TestFileReadError as e:
                    errors.append(f"{e.relpath} Failed to read test file: {e.cause}")
                    continue
                except (OSError, UnicodeDecodeError) as e:
                    errors.append(f"tests/ Failed to read test file: {e}")
                    continue

                if computed_hash != expected_hash:
                    errors.append(
                        f"{rel_posix} task '{tid}': criteria_hash mismatch (expected '{expected_hash}', computed '{computed_hash}')"
                    )
    return errors


def check_c5_no_symlinks(root: Path) -> list[str]:
    """C5: Forbid symlinks recursively across the workspace (excluding hidden directories)."""
    errors: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]

        symlink_dirs: list[str] = []
        for d in dirnames:
            dp = Path(dirpath) / d
            try:
                if dp.is_symlink():
                    rel_posix = dp.relative_to(root).as_posix()
                    errors.append(f"{rel_posix} Forbidden symlink directory detected: {d}")
                    symlink_dirs.append(d)
            except OSError as e:
                errors.append(f"{dp.relative_to(root).as_posix()} Failed to inspect directory: {e}")
        for sd in symlink_dirs:
            dirnames.remove(sd)

        for f in filenames:
            fp = Path(dirpath) / f
            try:
                if fp.is_symlink():
                    rel_posix = fp.relative_to(root).as_posix()
                    errors.append(f"{rel_posix} Forbidden symlink detected: {f}")
            except OSError as e:
                errors.append(f"{fp.relative_to(root).as_posix()} Failed to inspect file: {e}")
    return errors


def check_c6_metrics_manifest(root: Path) -> list[str]:
    """C6: Validate outputs/metrics_manifest.json structure and finite leaf values."""
    errors: list[str] = []
    manifest_path = root / "outputs" / "metrics_manifest.json"
    if not manifest_path.is_file():
        return errors

    rel_posix = manifest_path.relative_to(root).as_posix()
    try:
        content = manifest_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        errors.append(f"{rel_posix} Failed to read metrics_manifest: {e}")
        return errors

    try:
        data = json.loads(content)
    except Exception as e:
        errors.append(f"{rel_posix} Invalid metrics_manifest JSON: {e}")
        return errors

    if not isinstance(data, dict):
        errors.append(
            f"{rel_posix} metrics_manifest root must be an object (dict), got {type(data).__name__}"
        )
        return errors

    def validate_leaves(node: dict[str, Any], prefix: str) -> None:
        for k, v in node.items():
            key_path = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                validate_leaves(v, key_path)
            else:
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                    errors.append(
                        f"{rel_posix} Key path '{key_path}' leaf value must be a finite number (bool not allowed), got {v!r}"
                    )

    validate_leaves(data, "")
    return errors


def get_manifest_leaves(data: Any) -> list[float]:
    """Extract all finite leaf numbers from manifest data."""
    leaves: list[float] = []
    if isinstance(data, dict):
        for v in data.values():
            leaves.extend(get_manifest_leaves(v))
    elif not isinstance(data, bool) and isinstance(data, (int, float)):
        if math.isfinite(data):
            leaves.append(float(data))
    return leaves


def check_c7_untraceable_numbers(root: Path) -> list[str]:
    """C7: Validate that decimals in outputs/**/*.md match leaf values from outputs/metrics_manifest.json."""
    errors: list[str] = []
    manifest_path = root / "outputs" / "metrics_manifest.json"
    if not manifest_path.is_file():
        return errors

    rel_posix = manifest_path.relative_to(root).as_posix()
    try:
        content = manifest_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        errors.append(f"{rel_posix} Failed to read metrics_manifest: {e}")
        return errors

    try:
        data = json.loads(content)
    except Exception as e:
        errors.append(f"{rel_posix} Invalid metrics_manifest JSON: {e}")
        return errors

    if not isinstance(data, dict):
        errors.append(f"{rel_posix} metrics_manifest root must be an object (dict)")
        return errors

    leaves = get_manifest_leaves(data)

    outputs_dir = root / "outputs"
    if not outputs_dir.is_dir():
        return errors

    # Matches decimals optionally with negative sign and %, allowing sentence-ending punctuation,
    # but disallowing trailing digits or letters/underscores, and avoiding multi-number version strings (e.g. 3.11.2).
    num_pattern = re.compile(r"(?<![\w\.])(-?\d+\.\d+)(%?)(?!\.\d)(?!\d)(?![A-Za-z_])")

    for dirpath, dirnames, filenames in os.walk(outputs_dir, followlinks=False):
        dirnames[:] = [
            d for d in dirnames
            if not d.startswith(".") and d not in ("node_modules", "__pycache__")
        ]
        for f in filenames:
            if not f.endswith(".md"):
                continue
            fp = Path(dirpath) / f
            rel_md_posix = fp.relative_to(root).as_posix()
            try:
                md_text = fp.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                errors.append(f"{rel_md_posix} Failed to read markdown file: {e}")
                continue

            for idx, line in enumerate(md_text.splitlines(), 1):
                if "harness:ignore" in line:
                    continue
                for m in num_pattern.finditer(line):
                    num_str = m.group(1)
                    is_pct = m.group(2) == "%"
                    raw_token = m.group(0)

                    dec_part = num_str.split(".")[1]
                    d = len(dec_part)
                    target_val = float(num_str)

                    matched = False
                    for leaf in leaves:
                        val_to_check = leaf * 100 if is_pct else leaf
                        rounded = round(val_to_check, d)
                        if rounded == target_val or math.isclose(rounded, target_val, rel_tol=1e-9, abs_tol=1e-9):
                            matched = True
                            break

                    if not matched:
                        errors.append(
                            f"{rel_md_posix}:{idx} untraceable number: {raw_token}"
                        )
    return errors


def parse_args(argv: list[str]) -> tuple[Path, Optional[str]]:
    """Parse CLI arguments into workspace root and optional --hash task_id."""
    hash_task_id: Optional[str] = None
    root_path: Optional[Path] = None

    idx = 0
    while idx < len(argv):
        arg = argv[idx]
        if arg == "--hash":
            if idx + 1 < len(argv):
                hash_task_id = argv[idx + 1]
                idx += 2
                continue
            else:
                sys.exit(2)
        elif not arg.startswith("--") and root_path is None:
            root_path = Path(arg).resolve()
            idx += 1
        else:
            idx += 1

    root = root_path if root_path is not None else Path.cwd().resolve()
    return root, hash_task_id


def main() -> None:
    root, hash_task_id = parse_args(sys.argv[1:])

    # Mode: --hash TASK_ID
    if hash_task_id is not None:
        fl_paths = get_feature_lists(root)
        if not fl_paths:
            sys.exit(2)

        task_found: Optional[dict[str, Any]] = None
        for fl_path in fl_paths:
            rel_posix = fl_path.relative_to(root).as_posix()
            try:
                content = fl_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                sys.stderr.write(f"Failed to read {rel_posix}: {e}\n")
                sys.exit(2)

            if fl_path.suffix in (".yml", ".yaml"):
                try:
                    import yaml
                except ImportError:
                    sys.stderr.write("PyYAML is required but not installed\n")
                    sys.exit(2)
                try:
                    data = yaml.safe_load(content)
                except Exception as e:
                    sys.stderr.write(f"YAML parse error in {rel_posix}: {e}\n")
                    sys.exit(2)
            else:
                try:
                    data = json.loads(content)
                except Exception as e:
                    sys.stderr.write(f"JSON parse error in {rel_posix}: {e}\n")
                    sys.exit(2)

            if isinstance(data, dict):
                tasks = data.get("tasks")
                if isinstance(tasks, list):
                    for t in tasks:
                        if isinstance(t, dict) and t.get("id") == hash_task_id:
                            task_found = t
                            break
            if task_found is not None:
                break

        if task_found is None:
            sys.exit(2)

        try:
            h = compute_criteria_hash(root, task_found)
        except TestFileReadError as e:
            sys.stderr.write(f"Failed to read {e.relpath}: {e.cause}\n")
            sys.exit(2)
        except (OSError, UnicodeDecodeError) as e:
            sys.stderr.write(f"Failed to read test file: {e}\n")
            sys.exit(2)

        print(h)
        sys.exit(0)

    # Mode: check workspace
    print(f"[HARNESS-CHECK] Scanning workspace at: {root.as_posix()}")
    all_errors: list[str] = []

    all_errors.extend(check_c1_agents_md(root))
    all_errors.extend(check_c2_markdown_tables(root))
    all_errors.extend(check_c3_feature_list(root))
    all_errors.extend(check_c4_criteria_hash(root))
    all_errors.extend(check_c5_no_symlinks(root))
    all_errors.extend(check_c6_metrics_manifest(root))
    all_errors.extend(check_c7_untraceable_numbers(root))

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
