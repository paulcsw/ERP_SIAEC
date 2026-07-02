#!/usr/bin/env python3
"""Verify period-lock contract readiness for all operational axes."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.verify_acceptance import DEFAULT_MANIFEST, load_manifest


REQUIRED_FILES = [
    ROOT / "app" / "services" / "period_service.py",
    ROOT / "app" / "api" / "periods.py",
    ROOT / "tests" / "test_step4_period_locks.py",
]


def verify_period_lock_contract(phase: str = "P0", manifest_path: Path = DEFAULT_MANIFEST) -> Dict[str, Any]:
    manifest = load_manifest(manifest_path)
    errors: List[str] = []
    warnings: List[str] = []

    requirement = manifest.get("write_verification_requirements", {}).get("period_lock")
    if not requirement or not requirement.get("required"):
        errors.append("Manifest must define required period-lock verification.")

    expected_axes = {"Aircraft Control", "Workshop Floor", "System Control"}
    actual_axes = set(requirement.get("matrix_required_for_axes", [])) if requirement else set()
    if not expected_axes.issubset(actual_axes):
        errors.append("Period-lock matrix must cover Aircraft Control, Workshop Floor and System Control.")

    missing = [
        path.relative_to(ROOT).as_posix()
        for path in REQUIRED_FILES
        if not path.exists()
    ]
    if missing:
        errors.append("Missing period-lock files/tests: " + ", ".join(missing))

    if phase == "P0":
        warnings.append("P0 verifies period-lock harness readiness; full axis write coverage is enforced in later phases.")

    return {
        "ok": not errors,
        "phase": phase,
        "required_files": [path.relative_to(ROOT).as_posix() for path in REQUIRED_FILES],
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="P0")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = verify_period_lock_contract(phase=args.phase, manifest_path=args.manifest)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: period-lock contract for {args.phase}")
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
