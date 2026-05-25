"""005 Phase 2 attendance, notifications, and HasIssue automation

Adds shop-scoped attendance write controls, background job run history,
notification delivery tracking, and nullable task issue overrides.
"""
from alembic import op

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    IF COL_LENGTH('task_snapshots', 'has_issue_override') IS NULL
    BEGIN
        ALTER TABLE task_snapshots ADD has_issue_override BIT NULL
    END
    """)

    op.execute("""
    IF COL_LENGTH('shift_assignments', 'shop_id') IS NULL
    BEGIN
        ALTER TABLE shift_assignments ADD shop_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('shift_assignments', 'shop_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_shift_assignments_shop')
    BEGIN
        ALTER TABLE shift_assignments
            ADD CONSTRAINT fk_shift_assignments_shop
            FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF COL_LENGTH('shift_assignments', 'shop_id') IS NOT NULL
    BEGIN
        UPDATE sa
        SET shop_id = COALESCE(usa.shop_id, fallback_shop.id)
        FROM shift_assignments sa
        OUTER APPLY (
            SELECT TOP 1 shop_id
            FROM user_shop_access
            WHERE user_id = sa.user_id
            ORDER BY id
        ) usa
        OUTER APPLY (
            SELECT TOP 1 id
            FROM shops
            ORDER BY id
        ) fallback_shop
        WHERE sa.shop_id IS NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('shift_assignments', 'shop_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM shift_assignments WHERE shop_id IS NULL)
       AND EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('shift_assignments') AND name = 'shop_id' AND is_nullable = 1)
    BEGIN
        ALTER TABLE shift_assignments ALTER COLUMN shop_id BIGINT NOT NULL
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_shift_assignments_shop_date')
    BEGIN
        CREATE INDEX idx_shift_assignments_shop_date ON shift_assignments(shop_id, [date])
    END
    """)

    op.execute("""
    IF COL_LENGTH('attendance_events', 'shop_id') IS NULL
    BEGIN
        ALTER TABLE attendance_events ADD shop_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'shop_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_attendance_events_shop')
    BEGIN
        ALTER TABLE attendance_events
            ADD CONSTRAINT fk_attendance_events_shop
            FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'shop_id') IS NOT NULL
    BEGIN
        UPDATE ae
        SET shop_id = COALESCE(usa.shop_id, fallback_shop.id)
        FROM attendance_events ae
        OUTER APPLY (
            SELECT TOP 1 shop_id
            FROM user_shop_access
            WHERE user_id = ae.user_id
            ORDER BY id
        ) usa
        OUTER APPLY (
            SELECT TOP 1 id
            FROM shops
            ORDER BY id
        ) fallback_shop
        WHERE ae.shop_id IS NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'shop_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM attendance_events WHERE shop_id IS NULL)
       AND EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID('attendance_events') AND name = 'shop_id' AND is_nullable = 1)
    BEGIN
        ALTER TABLE attendance_events ALTER COLUMN shop_id BIGINT NOT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'is_void') IS NULL
    BEGIN
        ALTER TABLE attendance_events ADD is_void BIT NOT NULL DEFAULT 0
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'voided_at') IS NULL
    BEGIN
        ALTER TABLE attendance_events ADD voided_at DATETIMEOFFSET NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'voided_by') IS NULL
    BEGIN
        ALTER TABLE attendance_events ADD voided_by BIGINT NULL
        ALTER TABLE attendance_events
            ADD CONSTRAINT fk_attendance_events_voided_by
            FOREIGN KEY (voided_by) REFERENCES users(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_attendance_events_shop_date')
    BEGIN
        CREATE INDEX idx_attendance_events_shop_date ON attendance_events(shop_id, [date])
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_attendance_events_user_date')
    BEGIN
        CREATE INDEX idx_attendance_events_user_date ON attendance_events(user_id, [date])
    END
    """)

    op.execute("""
    IF OBJECT_ID('background_job_runs', 'U') IS NULL
    BEGIN
        CREATE TABLE background_job_runs (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            job_type NVARCHAR(80) NOT NULL,
            status NVARCHAR(20) NOT NULL,
            started_at DATETIMEOFFSET NOT NULL DEFAULT GETUTCDATE(),
            finished_at DATETIMEOFFSET NULL,
            details_json NVARCHAR(MAX) NULL,
            error NVARCHAR(MAX) NULL
        )
    END
    """)

    op.execute("""
    IF OBJECT_ID('notification_deliveries', 'U') IS NULL
    BEGIN
        CREATE TABLE notification_deliveries (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            event_type NVARCHAR(80) NOT NULL,
            channel NVARCHAR(20) NOT NULL,
            recipient NVARCHAR(500) NULL,
            subject NVARCHAR(300) NULL,
            payload_json NVARCHAR(MAX) NOT NULL,
            status NVARCHAR(20) NOT NULL DEFAULT 'PENDING',
            attempts INT NOT NULL DEFAULT 0,
            next_attempt_at DATETIMEOFFSET NULL,
            sent_at DATETIMEOFFSET NULL,
            last_error NVARCHAR(MAX) NULL,
            source_entity_type NVARCHAR(80) NULL,
            source_entity_id BIGINT NULL,
            created_at DATETIMEOFFSET NOT NULL DEFAULT GETUTCDATE(),
            updated_at DATETIMEOFFSET NOT NULL DEFAULT GETUTCDATE()
        )
    END
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS notification_deliveries")
    op.execute("DROP TABLE IF EXISTS background_job_runs")
    op.execute("DROP INDEX IF EXISTS idx_attendance_events_user_date ON attendance_events")
    op.execute("DROP INDEX IF EXISTS idx_attendance_events_shop_date ON attendance_events")
    op.execute("DROP INDEX IF EXISTS idx_shift_assignments_shop_date ON shift_assignments")
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_attendance_events_voided_by')
    BEGIN
        ALTER TABLE attendance_events DROP CONSTRAINT fk_attendance_events_voided_by
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_attendance_events_shop')
    BEGIN
        ALTER TABLE attendance_events DROP CONSTRAINT fk_attendance_events_shop
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_shift_assignments_shop')
    BEGIN
        ALTER TABLE shift_assignments DROP CONSTRAINT fk_shift_assignments_shop
    END
    """)
    op.execute("""
    DECLARE @constraint_name NVARCHAR(200)
    SELECT @constraint_name = dc.name
    FROM sys.default_constraints dc
    JOIN sys.columns c ON dc.parent_object_id = c.object_id AND dc.parent_column_id = c.column_id
    WHERE dc.parent_object_id = OBJECT_ID('attendance_events') AND c.name = 'is_void'
    IF @constraint_name IS NOT NULL
    BEGIN
        EXEC('ALTER TABLE attendance_events DROP CONSTRAINT [' + @constraint_name + ']')
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'voided_by') IS NOT NULL
    BEGIN
        ALTER TABLE attendance_events DROP COLUMN voided_by
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'voided_at') IS NOT NULL
    BEGIN
        ALTER TABLE attendance_events DROP COLUMN voided_at
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'is_void') IS NOT NULL
    BEGIN
        ALTER TABLE attendance_events DROP COLUMN is_void
    END
    """)
    op.execute("""
    IF COL_LENGTH('attendance_events', 'shop_id') IS NOT NULL
    BEGIN
        ALTER TABLE attendance_events DROP COLUMN shop_id
    END
    """)
    op.execute("""
    IF COL_LENGTH('shift_assignments', 'shop_id') IS NOT NULL
    BEGIN
        ALTER TABLE shift_assignments DROP COLUMN shop_id
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_snapshots', 'has_issue_override') IS NOT NULL
    BEGIN
        ALTER TABLE task_snapshots DROP COLUMN has_issue_override
    END
    """)
