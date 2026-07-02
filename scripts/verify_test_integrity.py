#!/usr/bin/env python3
"""Verify baseline tests were not deleted, skipped, xfailed, or rewritten."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.collect_baseline_inventory import collect_test_inventory


DEFAULT_BASELINE = ROOT / "outputs" / "baseline_test_inventory.json"


def _load_baseline(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def analyze_integrity(
    baseline_path: Path = DEFAULT_BASELINE,
    tests_root: Optional[Path] = None,
    allow_hash_changes: bool = False,
) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    if not baseline_path.exists():
        return {
            "ok": False,
            "errors": [f"Baseline test inventory missing: {baseline_path}"],
            "warnings": warnings,
        }

    baseline = _load_baseline(baseline_path)
    current = collect_test_inventory(tests_root=tests_root)

    baseline_files = {entry["path"]: entry for entry in baseline.get("test_files", [])}
    current_files = {entry["path"]: entry for entry in current.get("test_files", [])}

    missing = sorted(set(baseline_files) - set(current_files))
    added = sorted(set(current_files) - set(baseline_files))
    changed: List[str] = []
    skip_increases: List[str] = []
    xfail_increases: List[str] = []
    test_count_decreases: List[str] = []

    for path, baseline_entry in baseline_files.items():
        current_entry = current_files.get(path)
        if current_entry is None:
            continue
        if baseline_entry.get("sha256") != current_entry.get("sha256"):
            changed.append(path)
        if current_entry.get("skip_marker_count", 0) > baseline_entry.get("skip_marker_count", 0):
            skip_increases.append(path)
        if current_entry.get("xfail_marker_count", 0) > baseline_entry.get("xfail_marker_count", 0):
            xfail_increases.append(path)
        if current_entry.get("test_function_count", 0) < baseline_entry.get("test_function_count", 0):
            test_count_decreases.append(path)

    if missing:
        errors.append(f"Deleted baseline test files: {', '.join(missing)}")
    if skip_increases:
        errors.append(f"Skip markers increased in baseline tests: {', '.join(skip_increases)}")
    if xfail_increases:
        errors.append(f"Xfail markers increased in baseline tests: {', '.join(xfail_increases)}")
    if test_count_decreases:
        errors.append(f"Test function counts decreased: {', '.join(test_count_decreases)}")
    if changed and not allow_hash_changes:
        errors.append(
            "Baseline test file hashes changed: "
            + ", ".join(changed)
            + ". Pass --allow-hash-changes only after explicit review."
        )
    elif changed:
        warnings.append(f"Baseline test hashes changed with override: {', '.join(changed)}")

    return {
        "ok": not errors,
        "baseline": baseline_path.as_posix(),
        "baseline_test_file_count": len(baseline_files),
        "current_test_file_count": len(current_files),
        "added_test_files": added,
        "missing_test_files": missing,
        "changed_test_files": changed,
        "skip_increases": skip_increases,
        "xfail_increases": xfail_increases,
        "test_count_decreases": test_count_decreases,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--tests-root", type=Path, default=ROOT / "tests")
    parser.add_argument("--allow-hash-changes", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = analyze_integrity(
        baseline_path=args.baseline,
        tests_root=args.tests_root,
        allow_hash_changes=args.allow_hash_changes,
    )
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: test integrity")
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
