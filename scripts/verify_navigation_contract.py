#!/usr/bin/env python3
"""Verify navigation contract readiness for the current reorg phase."""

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

from scripts.verify_acceptance import DEFAULT_MANIFEST, load_manifest, phase_due, phase_index


BASE_TEMPLATE = ROOT / "app" / "templates" / "base.html"
AXIS_LABELS = ["Aircraft Control", "Workshop Floor", "System Control"]
LEGACY_DESKTOP_GROUP_LABELS = {
    "Main",
    "Tasks",
    "Overtime",
    "Admin",
    "RFO",
    "Notifications",
    "More",
}


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text)


def _extract_between(text: str, start_marker: str, end_marker: str) -> str:
    start = text.find(start_marker)
    if start == -1:
        return ""
    end = text.find(end_marker, start)
    if end == -1:
        return text[start:]
    return text[start:end + len(end_marker)]


def _extract_tag_block_by_id(text: str, tag: str, element_id: str) -> str:
    """Return a simple non-nested tag block whose opening tag carries id=element_id."""
    pattern = re.compile(
        rf"<{tag}\b(?=[^>]*\bid=[\"']{re.escape(element_id)}[\"'])[^>]*>.*?</{tag}>",
        flags=re.I | re.S,
    )
    match = pattern.search(text)
    return match.group(0) if match else ""


def _nav_section_labels(sidebar_text: str) -> List[str]:
    labels = re.findall(r'class="nav-section[^"]*">\s*([^<]+?)\s*</div>', sidebar_text)
    return [re.sub(r"\s+", " ", label).strip() for label in labels]


def verify_navigation_contract(phase: str = "P0", manifest_path: Path = DEFAULT_MANIFEST) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []
    manifest = load_manifest(manifest_path)

    if not BASE_TEMPLATE.exists():
        errors.append("Base template missing: app/templates/base.html")
        base_text = ""
    else:
        base_text = BASE_TEMPLATE.read_text(encoding="utf-8-sig", errors="replace")

    sidebar_text = _extract_tag_block_by_id(base_text, "nav", "sidebar-nav")
    mobile_text = _extract_between(base_text, '<div class="mob-tab-bar">', '<div id="toast-container"')
    plain_base = _strip_html(base_text)
    section_labels = _nav_section_labels(sidebar_text)
    missing_due_axis_labels: List[str] = []
    for label in AXIS_LABELS:
        due = any(
            route.get("axis") == label and route.get("route_type") == "primary_area" and phase_due(route.get("enforced_from"), phase)
            for route in manifest.get("canonical_route_expectations", [])
        )
        if due and label not in plain_base:
            missing_due_axis_labels.append(label)

    if missing_due_axis_labels:
        errors.append(
            "Missing due primary navigation labels: " + ", ".join(missing_due_axis_labels)
        )

    if phase_index(phase) >= 1:
        if section_labels != AXIS_LABELS:
            errors.append(
                "Desktop top-level navigation groups must be exactly "
                + " / ".join(AXIS_LABELS)
                + f"; got {section_labels}"
            )
        legacy_present = sorted(label for label in LEGACY_DESKTOP_GROUP_LABELS if label in section_labels)
        if legacy_present:
            errors.append("Legacy desktop navigation groups still present: " + ", ".join(legacy_present))
        mobile_plain = _strip_html(mobile_text)
        if "System Control" in mobile_plain:
            errors.append("Mobile shell must not expose full System Control.")
        for required_mobile_label in ("Today / Work", "OT", "More"):
            if required_mobile_label not in mobile_plain:
                errors.append(f"Mobile shell missing daily-first label: {required_mobile_label}")

    if phase == "P0":
        route_axes = {
            route.get("axis")
            for route in manifest.get("canonical_route_expectations", [])
            if route.get("route_type") == "primary_area"
        }
        missing_axes = sorted(set(AXIS_LABELS) - route_axes)
        if missing_axes:
            errors.append(
                "P0 manifest missing primary axis route expectations: " + ", ".join(missing_axes)
            )
        else:
            warnings.append("P0 records navigation contract only; primary axis labels are enforced from P1.")

    return {
        "ok": not errors,
        "phase": phase,
        "base_template": BASE_TEMPLATE.relative_to(ROOT).as_posix(),
        "axis_labels": AXIS_LABELS,
        "desktop_section_labels": section_labels,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="P0")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = verify_navigation_contract(phase=args.phase, manifest_path=args.manifest)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: navigation contract for {args.phase}")
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
