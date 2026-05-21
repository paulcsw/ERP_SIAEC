#!/usr/bin/env python3
"""Verify phase-aware canonical and legacy route contracts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.collect_baseline_inventory import collect_route_inventory
from scripts.verify_acceptance import DEFAULT_MANIFEST, load_manifest, phase_due


def _route_methods(route_inventory: Dict[str, Any]) -> Dict[str, Set[str]]:
    methods_by_path: Dict[str, Set[str]] = {}
    for route in route_inventory.get("routes", []):
        methods_by_path.setdefault(route.get("path", ""), set()).update(route.get("methods", []))
    return methods_by_path


def verify_route_contract(phase: str = "P0", manifest_path: Path = DEFAULT_MANIFEST) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []
    manifest = load_manifest(manifest_path)
    inventory = collect_route_inventory()

    if inventory.get("import_error"):
        errors.append(f"Unable to import app routes: {inventory['import_error']}")

    methods_by_path = _route_methods(inventory)
    enforced_expectations = []
    pending_expectations = []
    for expectation in manifest.get("canonical_route_expectations", []):
        if phase_due(expectation.get("enforced_from"), phase):
            enforced_expectations.append(expectation)
            expected_path = expectation["path"]
            if expected_path not in methods_by_path:
                errors.append(
                    f"Missing canonical route {expected_path} for {expectation.get('axis')} "
                    f"(enforced from {expectation.get('enforced_from')})"
                )
                continue
            missing_methods = set(expectation.get("required_methods", [])) - methods_by_path[expected_path]
            if missing_methods:
                errors.append(
                    f"Route {expected_path} missing methods: {', '.join(sorted(missing_methods))}"
                )
        else:
            pending_expectations.append(expectation)

    legacy_findings = []
    for policy in manifest.get("legacy_route_policy", []):
        prefix = policy["path_prefix"]
        present = sorted(path for path in methods_by_path if path == prefix or path.startswith(prefix + "/"))
        if present:
            legacy_findings.append({"path_prefix": prefix, "routes": present})
        if present and phase_due(policy.get("primary_forbidden_from"), phase):
            warnings.append(
                f"Legacy route prefix {prefix} is present; downstream phases must prove it is redirect or compatibility only."
            )

    if phase == "P0" and not manifest.get("canonical_route_expectations"):
        errors.append("P0 requires canonical_route_expectations to be defined.")

    return {
        "ok": not errors,
        "phase": phase,
        "route_count": inventory.get("route_count", 0),
        "enforced_expectation_count": len(enforced_expectations),
        "pending_expectation_count": len(pending_expectations),
        "legacy_findings": legacy_findings,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="P0")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = verify_route_contract(phase=args.phase, manifest_path=args.manifest)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: route contract for {args.phase}")
        print(
            f"Checked {result['route_count']} routes; "
            f"{result['enforced_expectation_count']} enforced, "
            f"{result['pending_expectation_count']} pending."
        )
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
