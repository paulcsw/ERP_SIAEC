#!/usr/bin/env python3
"""Validate the reorganization acceptance manifest and evidence report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs" / "reorg_acceptance_manifest.yml"
REQUIRED_PHASES = [f"P{i}" for i in range(9)]
REQUIRED_MANIFEST_KEYS = {
    "global_gates",
    "phase_gates",
    "canonical_route_expectations",
    "forbidden_top_level_labels",
    "forbidden_supervisor_facing_labels",
    "evidence_report",
    "test_integrity_requirements",
    "write_verification_requirements",
}


def phase_index(phase: str) -> int:
    phase = phase.upper()
    if not phase.startswith("P") or not phase[1:].isdigit():
        raise ValueError(f"Invalid phase id: {phase}")
    return int(phase[1:])


def phase_due(enforced_from: Optional[str], current_phase: str) -> bool:
    if not enforced_from:
        return True
    return phase_index(current_phase) >= phase_index(enforced_from)


def load_manifest(path: Path = DEFAULT_MANIFEST) -> Dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{path} must be JSON-compatible YAML so P0 gates remain dependency-free: {exc}"
        ) from exc


def evidence_path_for_phase(manifest: Dict[str, Any], phase: str) -> Path:
    template = manifest.get("evidence_report", {}).get(
        "path_template",
        "outputs/phase_<PHASE_ID>_verification.md",
    )
    return ROOT / template.replace("<PHASE_ID>", phase)


def validate_manifest(manifest: Dict[str, Any], phase: str = "P0") -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    missing_keys = sorted(REQUIRED_MANIFEST_KEYS - set(manifest))
    if missing_keys:
        errors.append(f"Manifest missing required keys: {', '.join(missing_keys)}")

    phase_sequence = manifest.get("phase_sequence", [])
    if phase_sequence != REQUIRED_PHASES:
        errors.append(f"phase_sequence must be {REQUIRED_PHASES}, got {phase_sequence}")

    phase_gates = manifest.get("phase_gates", {})
    missing_phases = [phase_id for phase_id in REQUIRED_PHASES if phase_id not in phase_gates]
    if missing_phases:
        errors.append(f"phase_gates missing phases: {', '.join(missing_phases)}")

    global_gates = manifest.get("global_gates", [])
    if not isinstance(global_gates, list) or len(global_gates) < 8:
        errors.append("global_gates must define the full verification loop.")
    else:
        gate_ids = [gate.get("id") for gate in global_gates]
        for required in [f"GLOBAL-G{i:02d}" for i in range(1, 12)]:
            if required not in gate_ids:
                errors.append(f"global_gates missing {required}")

    p0_gate_ids = {
        gate.get("id")
        for gate in phase_gates.get("P0", {}).get("gates", [])
    }
    for required in [f"P0-G{i:02d}" for i in range(1, 11)]:
        if required not in p0_gate_ids:
            errors.append(f"P0 phase gates missing {required}")

    route_expectations = manifest.get("canonical_route_expectations", [])
    expected_axes = {"Aircraft Control", "Workshop Floor", "System Control"}
    route_axes = {route.get("axis") for route in route_expectations}
    if not expected_axes.issubset(route_axes):
        errors.append("canonical_route_expectations must cover all three operational axes.")

    forbidden_top = manifest.get("forbidden_top_level_labels", [])
    forbidden_supervisor = manifest.get("forbidden_supervisor_facing_labels", [])
    if not forbidden_top:
        errors.append("forbidden_top_level_labels must not be empty.")
    if not forbidden_supervisor:
        errors.append("forbidden_supervisor_facing_labels must not be empty.")
    for item in forbidden_top + forbidden_supervisor:
        if not item.get("label") or not item.get("enforced_from"):
            errors.append("Forbidden label entries require label and enforced_from.")

    evidence = manifest.get("evidence_report", {})
    template_path = ROOT / evidence.get("template_path", "")
    if not template_path.exists():
        errors.append(f"Evidence report template missing: {template_path}")
    if "<PHASE_ID>" not in evidence.get("path_template", ""):
        errors.append("evidence_report.path_template must contain <PHASE_ID>.")

    integrity = manifest.get("test_integrity_requirements", {})
    for key in (
        "baseline_test_inventory",
        "baseline_route_inventory",
        "baseline_template_inventory",
    ):
        if not integrity.get(key):
            errors.append(f"test_integrity_requirements missing {key}.")

    write_requirements = manifest.get("write_verification_requirements", {})
    for key in ("rbac", "shop_access", "period_lock", "audit_log", "rfo_event"):
        if key not in write_requirements:
            errors.append(f"write_verification_requirements missing {key}.")

    try:
        phase_index(phase)
    except ValueError as exc:
        errors.append(str(exc))
    if phase not in REQUIRED_PHASES:
        warnings.append(f"{phase} is outside the P0-P8 phase sequence.")

    return {
        "ok": not errors,
        "phase": phase,
        "errors": errors,
        "warnings": warnings,
        "checked_manifest": DEFAULT_MANIFEST.relative_to(ROOT).as_posix(),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="P0")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--require-report", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result: Dict[str, Any]
    try:
        manifest = load_manifest(args.manifest)
        result = validate_manifest(manifest, phase=args.phase)
        if args.require_report:
            evidence_path = evidence_path_for_phase(manifest, args.phase)
            result["required_report"] = evidence_path.relative_to(ROOT).as_posix()
            if not evidence_path.exists():
                result["ok"] = False
                result.setdefault("errors", []).append(
                    f"Evidence report missing: {evidence_path.relative_to(ROOT).as_posix()}"
                )
    except Exception as exc:
        result = {
            "ok": False,
            "phase": args.phase,
            "errors": [f"{type(exc).__name__}: {exc}"],
            "warnings": [],
        }

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: acceptance manifest validation for {args.phase}")
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
