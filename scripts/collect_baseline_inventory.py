#!/usr/bin/env python3
"""Collect baseline test, route, and template inventories for reorg gates."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUTPUTS_DIR = ROOT / "outputs"
DEFAULT_TEST_INVENTORY = OUTPUTS_DIR / "baseline_test_inventory.json"
DEFAULT_ROUTE_INVENTORY = OUTPUTS_DIR / "baseline_route_inventory.json"
DEFAULT_TEMPLATE_INVENTORY = OUTPUTS_DIR / "baseline_template_inventory.json"

TEST_DEF_RE = re.compile(r"^\s*(?:async\s+def|def)\s+test_[A-Za-z0-9_]*\s*\(", re.MULTILINE)
SKIP_RE = re.compile(r"pytest\.mark\.skip|pytest\.skip|unittest\.skip")
XFAIL_RE = re.compile(r"pytest\.mark\.xfail|pytest\.xfail")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def _iter_files(root: Path, patterns: Iterable[str]) -> List[Path]:
    files: List[Path] = []
    for pattern in patterns:
        files.extend(root.rglob(pattern))
    return sorted(
        {
            path
            for path in files
            if path.is_file() and "__pycache__" not in path.parts
        },
        key=lambda p: p.as_posix(),
    )


def collect_test_inventory(tests_root: Optional[Path] = None) -> Dict[str, Any]:
    tests_root = tests_root or (ROOT / "tests")
    test_files = _iter_files(tests_root, ["*.py"]) if tests_root.exists() else []
    entries: List[Dict[str, Any]] = []
    for path in test_files:
        text = _read_text(path)
        entries.append(
            {
                "path": _rel(path),
                "size_bytes": path.stat().st_size,
                "sha256": _sha256(path),
                "test_function_count": len(TEST_DEF_RE.findall(text)),
                "skip_marker_count": len(SKIP_RE.findall(text)),
                "xfail_marker_count": len(XFAIL_RE.findall(text)),
            }
        )
    return {
        "schema_version": 1,
        "generated_at": _now(),
        "repository_root": ROOT.as_posix(),
        "tests_root": _rel(tests_root),
        "test_file_count": len(entries),
        "test_function_count": sum(entry["test_function_count"] for entry in entries),
        "test_files": entries,
    }


def collect_route_inventory() -> Dict[str, Any]:
    try:
        from app.main import app
    except Exception as exc:  # pragma: no cover - exercised only without app deps
        return {
            "schema_version": 1,
            "generated_at": _now(),
            "repository_root": ROOT.as_posix(),
            "route_count": 0,
            "routes": [],
            "import_error": f"{type(exc).__name__}: {exc}",
        }

    routes: List[Dict[str, Any]] = []
    for route in app.routes:
        methods = sorted(m for m in getattr(route, "methods", set()) if m not in {"HEAD", "OPTIONS"})
        endpoint = getattr(route, "endpoint", None)
        routes.append(
            {
                "path": getattr(route, "path", ""),
                "name": getattr(route, "name", ""),
                "methods": methods,
                "include_in_schema": bool(getattr(route, "include_in_schema", False)),
                "endpoint": (
                    f"{getattr(endpoint, '__module__', '')}.{getattr(endpoint, '__name__', '')}"
                    if endpoint
                    else ""
                ),
            }
        )
    routes.sort(key=lambda item: (item["path"], ",".join(item["methods"]), item["name"]))
    return {
        "schema_version": 1,
        "generated_at": _now(),
        "repository_root": ROOT.as_posix(),
        "route_count": len(routes),
        "routes": routes,
    }


def collect_template_inventory(templates_root: Optional[Path] = None) -> Dict[str, Any]:
    templates_root = templates_root or (ROOT / "app" / "templates")
    template_files = _iter_files(templates_root, ["*.html"]) if templates_root.exists() else []
    entries: List[Dict[str, Any]] = []
    for path in template_files:
        text = _read_text(path)
        entries.append(
            {
                "path": _rel(path),
                "size_bytes": path.stat().st_size,
                "sha256": _sha256(path),
                "line_count": text.count("\n") + (1 if text else 0),
            }
        )
    return {
        "schema_version": 1,
        "generated_at": _now(),
        "repository_root": ROOT.as_posix(),
        "templates_root": _rel(templates_root),
        "template_file_count": len(entries),
        "template_files": entries,
    }


def write_inventory(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def collect_all(tests_root: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    return {
        "tests": collect_test_inventory(tests_root=tests_root),
        "routes": collect_route_inventory(),
        "templates": collect_template_inventory(),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write baseline inventory files under outputs/.")
    parser.add_argument("--tests-root", type=Path, default=ROOT / "tests")
    parser.add_argument("--json", action="store_true", help="Print full JSON payload.")
    args = parser.parse_args(argv)

    inventory = collect_all(tests_root=args.tests_root)
    if args.write:
        write_inventory(DEFAULT_TEST_INVENTORY, inventory["tests"])
        write_inventory(DEFAULT_ROUTE_INVENTORY, inventory["routes"])
        write_inventory(DEFAULT_TEMPLATE_INVENTORY, inventory["templates"])

    if args.json:
        print(json.dumps(inventory, indent=2, sort_keys=True))
    else:
        print(
            "Collected baseline inventory: "
            f"{inventory['tests']['test_file_count']} test files, "
            f"{inventory['routes']['route_count']} routes, "
            f"{inventory['templates']['template_file_count']} templates."
        )
        if "import_error" in inventory["routes"]:
            print(f"Route import warning: {inventory['routes']['import_error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
