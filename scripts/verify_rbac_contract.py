#!/usr/bin/env python3
"""Verify RBAC contract readiness for reorganization gates."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.verify_acceptance import DEFAULT_MANIFEST, load_manifest


API_ROOT = ROOT / "app" / "api"
REQUIRED_RBAC_TESTS = [
    ROOT / "tests" / "test_auth.py",
    ROOT / "tests" / "test_users.py",
]


def _count_write_routes() -> Dict[str, int]:
    counts = {"post": 0, "patch": 0, "put": 0, "delete": 0, "role_guards": 0}
    if not API_ROOT.exists():
        return counts
    for path in API_ROOT.rglob("*.py"):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        counts["post"] += len(re.findall(r"@router\.post\(", text))
        counts["patch"] += len(re.findall(r"@router\.patch\(", text))
        counts["put"] += len(re.findall(r"@router\.put\(", text))
        counts["delete"] += len(re.findall(r"@router\.delete\(", text))
        counts["role_guards"] += text.count("require_role(") + text.count("get_current_user")
    return counts


def verify_rbac_contract(phase: str = "P0", manifest_path: Path = DEFAULT_MANIFEST) -> Dict[str, Any]:
    manifest = load_manifest(manifest_path)
    errors: List[str] = []
    warnings: List[str] = []

    rbac_requirements = manifest.get("write_verification_requirements", {}).get("rbac")
    if not rbac_requirements or not rbac_requirements.get("required"):
        errors.append("Manifest must define required RBAC write verification.")

    missing_tests = [
        path.relative_to(ROOT).as_posix()
        for path in REQUIRED_RBAC_TESTS
        if not path.exists()
    ]
    if missing_tests:
        errors.append("Missing RBAC tests: " + ", ".join(missing_tests))

    counts = _count_write_routes()
    total_writes = counts["post"] + counts["patch"] + counts["put"] + counts["delete"]
    if total_writes and counts["role_guards"] == 0:
        errors.append("Write routes exist but no RBAC guard references were found.")

    if phase == "P0":
        warnings.append("P0 verifies RBAC contract readiness; full cross-axis write matrix is enforced in later phases.")

    return {
        "ok": not errors,
        "phase": phase,
        "write_route_counts": counts,
        "required_tests": [path.relative_to(ROOT).as_posix() for path in REQUIRED_RBAC_TESTS],
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="P0")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = verify_rbac_contract(phase=args.phase, manifest_path=args.manifest)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: RBAC contract for {args.phase}")
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
