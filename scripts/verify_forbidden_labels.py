#!/usr/bin/env python3
"""Scan phase-aware forbidden labels in user-facing code."""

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


SCAN_ROOTS = [ROOT / "app" / "templates", ROOT / "app" / "views"]
SCAN_PATTERNS = ["*.html", "*.py"]


def _iter_scan_files() -> List[Path]:
    files: List[Path] = []
    for root in SCAN_ROOTS:
        if not root.exists():
            continue
        for pattern in SCAN_PATTERNS:
            files.extend(root.rglob(pattern))
    return sorted(
        {
            path
            for path in files
            if path.is_file() and "__pycache__" not in path.parts
        },
        key=lambda p: p.as_posix(),
    )


def _label_pattern(label: str) -> re.Pattern[str]:
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(label) + r"(?![A-Za-z0-9_])")


def _line_findings(path: Path, label: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    pattern = _label_pattern(label)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    for line_no, line in enumerate(text.splitlines(), start=1):
        if pattern.search(line):
            findings.append(
                {
                    "path": path.relative_to(ROOT).as_posix(),
                    "line": line_no,
                    "label": label,
                    "snippet": line.strip()[:180],
                }
            )
    return findings


def _extract_between(text: str, start_marker: str, end_marker: str) -> str:
    start = text.find(start_marker)
    if start == -1:
        return ""
    end = text.find(end_marker, start)
    if end == -1:
        return text[start:]
    return text[start:end + len(end_marker)]


def _find_label_in_text(text: str, label: str, source: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    pattern = _label_pattern(label)
    for line_no, line in enumerate(text.splitlines(), start=1):
        if pattern.search(line):
            findings.append(
                {
                    "path": source,
                    "line": line_no,
                    "label": label,
                    "snippet": line.strip()[:180],
                }
            )
    return findings


def verify_forbidden_labels(phase: str = "P0", manifest_path: Path = DEFAULT_MANIFEST) -> Dict[str, Any]:
    manifest = load_manifest(manifest_path)
    errors: List[str] = []
    warnings: List[str] = []
    findings: List[Dict[str, Any]] = []
    due_labels: List[str] = []
    pending_labels: List[str] = []

    top_label_entries = manifest.get("forbidden_top_level_labels", [])
    supervisor_label_entries = manifest.get("forbidden_supervisor_facing_labels", [])
    label_entries = top_label_entries + supervisor_label_entries
    if not label_entries:
        errors.append("Manifest has no forbidden label entries.")

    files = _iter_scan_files()
    scan_scope = "all_user_facing_files"
    if phase_index(phase) >= 8:
        scan_scope = "current_primary_shell_and_supervisor_surfaces"
    if phase_index(phase) <= 8:
        if scan_scope == "all_user_facing_files":
            scan_scope = "desktop_nav_and_mobile_shell"
        base_path = ROOT / "app" / "templates" / "base.html"
        base_text = base_path.read_text(encoding="utf-8-sig", errors="replace") if base_path.exists() else ""
        sidebar_text = _extract_between(base_text, '<nav id="sidebar-nav"', "</nav>")
        if not sidebar_text:
            sidebar_text = _extract_between(base_text, '<nav\n    id="sidebar-nav"', "</nav>")
        mobile_text = _extract_between(base_text, '<div class="mob-tab-bar">', '<div id="toast-container"')
        p3_template_path = ROOT / "app" / "templates" / "workshop" / "checkin.html"
        p3_template_text = (
            p3_template_path.read_text(encoding="utf-8-sig", errors="replace")
            if p3_template_path.exists()
            else ""
        )
        p4_template_path = ROOT / "app" / "templates" / "aircraft_control" / "board.html"
        p4_template_text = (
            p4_template_path.read_text(encoding="utf-8-sig", errors="replace")
            if p4_template_path.exists()
            else ""
        )
        p5_template_path = ROOT / "app" / "templates" / "aircraft_control" / "meeting.html"
        p5_template_text = (
            p5_template_path.read_text(encoding="utf-8-sig", errors="replace")
            if p5_template_path.exists()
            else ""
        )
        p6_template_paths = [
            ROOT / "app" / "templates" / "workshop" / "today.html",
            ROOT / "app" / "templates" / "workshop" / "assignments.html",
            ROOT / "app" / "templates" / "workshop" / "ot.html",
        ]
        p6_template_text = "\n".join(
            path.read_text(encoding="utf-8-sig", errors="replace")
            for path in p6_template_paths
            if path.exists()
        )
        p7_template_paths = [
            ROOT / "app" / "templates" / "system" / "periods.html",
            ROOT / "app" / "templates" / "system" / "notifications.html",
            ROOT / "app" / "templates" / "system" / "audit.html",
            ROOT / "app" / "templates" / "admin" / "users.html",
            ROOT / "app" / "templates" / "admin" / "shops.html",
            ROOT / "app" / "templates" / "admin" / "reference.html",
            ROOT / "app" / "templates" / "admin" / "settings.html",
        ]
        p7_template_text = "\n".join(
            path.read_text(encoding="utf-8-sig", errors="replace")
            for path in p7_template_paths
            if path.exists()
        )
        top_level_text = "\n".join(
            line
            for line in sidebar_text.splitlines()
            if 'class="nav-section' in line
        )
        for entry in top_label_entries:
            label = entry.get("label")
            if not label:
                continue
            if phase_due(entry.get("enforced_from"), phase):
                due_labels.append(label)
                findings.extend(_find_label_in_text(top_level_text, label, "app/templates/base.html#sidebar-nav-sections"))
            else:
                pending_labels.append(label)
        for entry in supervisor_label_entries:
            label = entry.get("label")
            if not label:
                continue
            if phase_due(entry.get("enforced_from"), phase):
                due_labels.append(label)
                findings.extend(_find_label_in_text(sidebar_text, label, "app/templates/base.html#sidebar-nav"))
                findings.extend(_find_label_in_text(mobile_text, label, "app/templates/base.html#mobile-shell"))
                if phase_index(phase) >= 3:
                    findings.extend(
                        _find_label_in_text(
                            p3_template_text,
                            label,
                            "app/templates/workshop/checkin.html",
                        )
                    )
                if phase_index(phase) >= 4:
                    findings.extend(
                        _find_label_in_text(
                            p4_template_text,
                            label,
                            "app/templates/aircraft_control/board.html",
                        )
                    )
                if phase_index(phase) >= 5:
                    findings.extend(
                        _find_label_in_text(
                            p5_template_text,
                            label,
                            "app/templates/aircraft_control/meeting.html",
                        )
                    )
                if phase_index(phase) >= 6:
                    findings.extend(
                        _find_label_in_text(
                            p6_template_text,
                            label,
                            "app/templates/workshop/p6-surfaces",
                        )
                    )
                if phase_index(phase) >= 7:
                    findings.extend(
                        _find_label_in_text(
                            p7_template_text,
                            label,
                            "app/templates/system/p7-surfaces",
                        )
                    )
            else:
                pending_labels.append(label)
    else:
        for entry in label_entries:
            label = entry.get("label")
            if not label:
                continue
            if phase_due(entry.get("enforced_from"), phase):
                due_labels.append(label)
                for path in files:
                    findings.extend(_line_findings(path, label))
            else:
                pending_labels.append(label)

    if findings:
        errors.append(
            f"Found {len(findings)} forbidden label occurrence(s) enforced for {phase}."
        )

    if phase == "P0":
        warnings.append(
            "P0 validates scanner readiness only; current legacy labels become hard failures in later phases."
        )

    return {
        "ok": not errors,
        "phase": phase,
        "scan_scope": scan_scope,
        "scanned_file_count": len(files),
        "due_labels": sorted(set(due_labels)),
        "pending_labels": sorted(set(pending_labels)),
        "finding_count": len(findings),
        "findings": findings[:100],
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="P0")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = verify_forbidden_labels(phase=args.phase, manifest_path=args.manifest)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"{status}: forbidden label check for {args.phase}")
        print(
            f"Scanned {result['scanned_file_count']} files; "
            f"{len(result['due_labels'])} due labels, "
            f"{len(result['pending_labels'])} pending labels."
        )
        for warning in result.get("warnings", []):
            print(f"WARNING: {warning}")
        for error in result.get("errors", []):
            print(f"ERROR: {error}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
