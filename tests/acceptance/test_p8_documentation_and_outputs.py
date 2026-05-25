"""P8 documentation, deployment and final-output acceptance tests."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

REQUIRED_DOCS = [
    ROOT / "docs" / "operator_feature_guide_v3.md",
    ROOT / "docs" / "admin_system_control_guide.md",
    ROOT / "docs" / "supervisor_quick_checkin_guide.md",
    ROOT / "docs" / "meeting_console_runbook.md",
    ROOT / "docs" / "month_close_runbook.md",
    ROOT / "docs" / "deployment_runbook.md",
    ROOT / "docs" / "release_notes.md",
]

REQUIRED_OUTPUTS = [
    ROOT / "outputs" / "final_acceptance_report.md",
    ROOT / "outputs" / "test_summary.txt",
    ROOT / "outputs" / "migration_summary.txt",
    ROOT / "outputs" / "route_contract_summary.txt",
    ROOT / "outputs" / "security_rbac_summary.txt",
    ROOT / "outputs" / "period_lock_summary.txt",
    ROOT / "outputs" / "ui_contract_summary.txt",
    ROOT / "outputs" / "phase_P8_verification.md",
]


def test_p8_manifest_defines_final_hardening_gates():
    manifest = json.loads((ROOT / "docs" / "reorg_acceptance_manifest.yml").read_text())
    assert manifest["current_contract_phase"] == "P8"
    p8 = manifest["phase_gates"]["P8"]
    assert p8["name"] == "Hardening, Documentation and Deployment"
    gate_ids = {gate["id"] for gate in p8["gates"]}
    assert {f"P8-G{i:02d}" for i in range(1, 18)} <= gate_ids
    assert "tests/acceptance/test_p8_business_scenarios.py" in p8["business_scenario_tests"]
    assert "tests/acceptance/test_p8_migration_readiness.py" in p8["business_scenario_tests"]


def test_p8_required_docs_use_new_product_structure():
    axes = ("Aircraft Control", "Workshop Floor", "System Control")
    for path in REQUIRED_DOCS:
        assert path.exists(), path
        text = path.read_text(encoding="utf-8")
        for axis in axes:
            assert axis in text, f"{axis} missing from {path}"


def test_p8_docs_do_not_present_legacy_structure_as_current():
    legacy_markers = (
        "Dashboard ->",
        "Tasks ->",
        "Tasks Entry ->",
        "RFO ->",
        "Admin shortcuts ->",
    )
    for path in REQUIRED_DOCS:
        text = path.read_text(encoding="utf-8")
        before_legacy = text.split("## Legacy Redirect Mapping", 1)[0]
        for marker in legacy_markers:
            assert marker not in before_legacy, f"{marker} appears before legacy mapping in {path}"


def test_p8_deployment_runbook_is_complete():
    text = (ROOT / "docs" / "deployment_runbook.md").read_text(encoding="utf-8")
    for required in (
        "docker compose",
        "DATABASE_URL",
        "SECRET_KEY",
        "alembic -c alembic/alembic.ini upgrade head",
        "backup",
        "Rollback Approach",
        "/health",
        "migration head",
        "Seed and Import Smoke",
        "AUTH_MODE",
    ):
        assert required in text


def test_p8_final_output_files_exist():
    for path in REQUIRED_OUTPUTS:
        assert path.exists(), path
        text = path.read_text(encoding="utf-8")
        assert text.strip(), path
    report = (ROOT / "outputs" / "final_acceptance_report.md").read_text(encoding="utf-8")
    for gate_id in [f"P8-G{i:02d}" for i in range(1, 18)]:
        assert gate_id in report
