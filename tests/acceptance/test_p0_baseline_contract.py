"""P0 acceptance tests for the reorganization gate harness."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs" / "reorg_acceptance_manifest.yml"
SCRIPT_PATHS = [
    ROOT / "scripts" / "collect_baseline_inventory.py",
    ROOT / "scripts" / "verify_test_integrity.py",
    ROOT / "scripts" / "verify_acceptance.py",
    ROOT / "scripts" / "verify_navigation_contract.py",
    ROOT / "scripts" / "verify_forbidden_labels.py",
    ROOT / "scripts" / "verify_route_contract.py",
    ROOT / "scripts" / "verify_rbac_contract.py",
    ROOT / "scripts" / "verify_period_lock_contract.py",
    ROOT / "scripts" / "verify_ui_contract.py",
]
BASELINE_OUTPUTS = [
    ROOT / "outputs" / "baseline_test_inventory.json",
    ROOT / "outputs" / "baseline_route_inventory.json",
    ROOT / "outputs" / "baseline_template_inventory.json",
]


def _load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_exists_and_defines_all_phases():
    assert MANIFEST.exists()
    manifest = _load_manifest()
    assert manifest["phase_sequence"] == [f"P{i}" for i in range(9)]
    assert set(manifest["phase_gates"]) == {f"P{i}" for i in range(9)}


def test_global_gates_are_defined():
    manifest = _load_manifest()
    global_gates = manifest.get("global_gates", [])
    assert len(global_gates) >= 11
    gate_ids = {gate["id"] for gate in global_gates}
    assert {f"GLOBAL-G{i:02d}" for i in range(1, 12)}.issubset(gate_ids)


def test_required_scripts_exist_are_executable_and_importable():
    for script_path in SCRIPT_PATHS:
        assert script_path.exists(), f"missing script: {script_path}"
        assert os.access(script_path, os.X_OK), f"script is not executable: {script_path}"
        spec = importlib.util.spec_from_file_location(script_path.stem, script_path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert hasattr(module, "main"), f"script lacks main(): {script_path}"


def test_baseline_inventories_exist_and_are_nonempty():
    for output_path in BASELINE_OUTPUTS:
        assert output_path.exists(), f"missing baseline output: {output_path}"
        payload = json.loads(output_path.read_text(encoding="utf-8"))
        assert payload["schema_version"] == 1
    test_inventory = json.loads(BASELINE_OUTPUTS[0].read_text(encoding="utf-8"))
    route_inventory = json.loads(BASELINE_OUTPUTS[1].read_text(encoding="utf-8"))
    template_inventory = json.loads(BASELINE_OUTPUTS[2].read_text(encoding="utf-8"))
    assert test_inventory["test_file_count"] > 0
    assert route_inventory["route_count"] > 0
    assert template_inventory["template_file_count"] > 0


def test_test_integrity_checker_detects_deleted_test_files(tmp_path):
    sys.path.insert(0, str(ROOT))
    from scripts.collect_baseline_inventory import collect_test_inventory

    tests_root = tmp_path / "tests"
    tests_root.mkdir()
    test_file = tests_root / "test_guard.py"
    test_file.write_text("def test_guard():\n    assert True\n", encoding="utf-8")
    baseline = collect_test_inventory(tests_root=tests_root)
    baseline_path = tmp_path / "baseline_test_inventory.json"
    baseline_path.write_text(json.dumps(baseline), encoding="utf-8")

    test_file.unlink()
    result = subprocess.run(
        [
            sys.executable,
            "scripts/verify_test_integrity.py",
            "--baseline",
            str(baseline_path),
            "--tests-root",
            str(tests_root),
            "--json",
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Deleted baseline test files" in result.stdout


def test_evidence_report_template_exists():
    manifest = _load_manifest()
    template_path = ROOT / manifest["evidence_report"]["template_path"]
    assert template_path.exists()
    template = template_path.read_text(encoding="utf-8")
    for required in manifest["evidence_report"]["required_sections"]:
        assert required.replace("_", " ").title().split()[0] in template
