"""P8 migration readiness acceptance tests."""

from __future__ import annotations

import re
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_CFG = ROOT / "alembic" / "alembic.ini"
VERSIONS = ROOT / "alembic" / "versions"


def _upgrade_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"def upgrade\(\) -> None:\n(?P<body>.*?)(?:\ndef downgrade\(\) -> None:|\Z)", text, re.S)
    assert match, f"upgrade body not found in {path}"
    return match.group("body")


def test_p8_fresh_upgrade_has_single_alembic_head():
    script = ScriptDirectory.from_config(Config(str(ALEMBIC_CFG)))
    assert script.get_heads() == ["012"]
    assert script.get_current_head() == "012"


def test_p8_existing_db_upgrade_migrations_are_additive():
    migration_paths = [
        VERSIONS / "009_rfo_current_state_foundation.py",
        VERSIONS / "010_meeting_console.py",
        VERSIONS / "011_workshop_floor_integration.py",
        VERSIONS / "012_ot_overtime_reason.py",
    ]
    for path in migration_paths:
        body = _upgrade_body(path).upper()
        assert "DROP TABLE" not in body
        assert "DROP COLUMN" not in body
        assert "DELETE FROM" not in body
        assert "TRUNCATE TABLE" not in body

    p9 = _upgrade_body(migration_paths[0])
    assert "task_items" not in p9
    assert "task_snapshots" not in p9
    assert "IF OBJECT_ID('rfo_events', 'U') IS NULL" in p9
    assert "IF OBJECT_ID('rfo_current_state', 'U') IS NULL" in p9

    p10 = _upgrade_body(migration_paths[1])
    assert "IF OBJECT_ID('meeting_sessions', 'U') IS NULL" in p10
    assert "IF OBJECT_ID('meeting_decisions', 'U') IS NULL" in p10
    assert "IF OBJECT_ID('action_items', 'U') IS NULL" in p10

    p11 = _upgrade_body(migration_paths[2])
    assert "IF COL_LENGTH('daily_assignments', 'work_package_id') IS NULL" in p11
    assert "IF COL_LENGTH('daily_assignments', 'assignment_status') IS NULL" in p11

    p12 = _upgrade_body(migration_paths[3])
    assert "OVERTIME" in p12
    assert "ck_ot_requests_reason_code" in p12
