"""006 Attendance roster workflow

Adds team-scoped roster metadata, absence reasons, and shift swap history.
"""
from alembic import op

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    IF COL_LENGTH('shift_assignments', 'team_code') IS NULL
    BEGIN
        ALTER TABLE shift_assignments ADD team_code NVARCHAR(50) NULL
    END
    """)

    op.execute("""
    IF COL_LENGTH('attendance_events', 'absence_reason') IS NULL
    BEGIN
        ALTER TABLE attendance_events ADD absence_reason NVARCHAR(40) NULL
    END
    """)

    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM shift_templates WHERE code = 'WORK')
    BEGIN
        INSERT INTO shift_templates (code, start_time, end_time, paid_break_minutes)
        VALUES ('WORK', CAST('08:00:00' AS TIME), CAST('17:00:00' AS TIME), 60)
    END
    """)

    op.execute("""
    IF OBJECT_ID('shift_swap_requests', 'U') IS NULL
    BEGIN
        CREATE TABLE shift_swap_requests (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            shop_id BIGINT NOT NULL
                CONSTRAINT fk_shift_swap_requests_shop
                REFERENCES shops(id) ON DELETE NO ACTION,
            from_assignment_id BIGINT NOT NULL
                CONSTRAINT fk_shift_swap_requests_from_assignment
                REFERENCES shift_assignments(id) ON DELETE NO ACTION,
            to_assignment_id BIGINT NOT NULL
                CONSTRAINT fk_shift_swap_requests_to_assignment
                REFERENCES shift_assignments(id) ON DELETE NO ACTION,
            requested_by BIGINT NOT NULL
                CONSTRAINT fk_shift_swap_requests_requested_by
                REFERENCES users(id) ON DELETE NO ACTION,
            approved_by BIGINT NULL
                CONSTRAINT fk_shift_swap_requests_approved_by
                REFERENCES users(id) ON DELETE NO ACTION,
            status NVARCHAR(20) NOT NULL DEFAULT 'PENDING',
            reason NVARCHAR(MAX) NULL,
            created_at DATETIMEOFFSET NOT NULL DEFAULT GETUTCDATE(),
            resolved_at DATETIMEOFFSET NULL
        )
    END
    """)

    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_shift_swap_requests_shop_status')
    BEGIN
        CREATE INDEX idx_shift_swap_requests_shop_status
            ON shift_swap_requests(shop_id, status)
    END
    """)

    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_shift_swap_requests_assignments')
    BEGIN
        CREATE INDEX idx_shift_swap_requests_assignments
            ON shift_swap_requests(from_assignment_id, to_assignment_id)
    END
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_shift_swap_requests_assignments ON shift_swap_requests")
    op.execute("DROP INDEX IF EXISTS idx_shift_swap_requests_shop_status ON shift_swap_requests")
    op.execute("DROP TABLE IF EXISTS shift_swap_requests")
    op.execute("""
    IF COL_LENGTH('attendance_events', 'absence_reason') IS NOT NULL
    BEGIN
        ALTER TABLE attendance_events DROP COLUMN absence_reason
    END
    """)
    op.execute("""
    IF COL_LENGTH('shift_assignments', 'team_code') IS NOT NULL
    BEGIN
        ALTER TABLE shift_assignments DROP COLUMN team_code
    END
    """)
