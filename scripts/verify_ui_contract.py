#!/usr/bin/env python3
"""Verify phase-aware UI and SSR route contract readiness."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.collect_baseline_inventory import collect_route_inventory, collect_template_inventory
from scripts.verify_acceptance import DEFAULT_MANIFEST, load_manifest, phase_due


def verify_ui_contract(phase: str = "P0", manifest_path: Path = DEFAULT_MANIFEST) -> Dict[str, Any]:
    manifest = load_manifest(manifest_path)
    templates = collect_template_inventory()
    routes = collect_route_inventory()
    errors: List[str] = []
    warnings: List[str] = []

    if routes.get("import_error"):
        errors.append(f"Unable to import app routes: {routes['import_error']}")

    if templates.get("template_file_count", 0) == 0:
        errors.append("No Jinja templates found under app/templates.")

    required_baseline = ROOT / manifest.get("test_integrity_requirements", {}).get(
        "baseline_template_inventory",
        "outputs/baseline_template_inventory.json",
    )
    if phase == "P0" and not required_baseline.exists():
        errors.append(
            f"P0 requires baseline template inventory: {required_baseline.relative_to(ROOT).as_posix()}"
        )

    html_get_routes = [
        route
        for route in routes.get("routes", [])
        if "GET" in route.get("methods", [])
        and not route.get("path", "").startswith("/api/")
        and route.get("path") not in {"/health", "/favicon.ico"}
    ]

    due_ui_routes = [
        route
        for route in manifest.get("canonical_route_expectations", [])
        if "GET" in route.get("required_methods", []) and phase_due(route.get("enforced_from"), phase)
    ]
    route_paths = {route.get("path") for route in routes.get("routes", [])}
    missing_due = [
        route["path"]
        for route in due_ui_routes
        if route["path"] not in route_paths
    ]
    if missing_due:
        errors.append("Missing due UI routes: " + ", ".join(missing_due))

    if phase == "P0":
        warnings.append("P0 checks SSR/template inventory only; canonical UI route rendering is enforced from later phases.")

    return {
        "ok": not errors,
        "phase": phase,
        "template_file_count": templates.get("template_file_count", 0),
        "html_get_route_count": len(html_get_routes),
        "due_ui_route_count": len(due_ui_routes),
        "missing_due_ui_routes": missing_due,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="P0")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = verify_ui_contract(phase=args.phase, manifest_path=args.manifest)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: UI contract for {args.phase}")
        print(
            f"{result['template_file_count']} templates; "
            f"{result['html_get_route_count']} SSR GET routes."
        )
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
