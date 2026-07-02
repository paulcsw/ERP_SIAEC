"""012 add OVERTIME OT reason

Expands the OT reason check constraint so workshop recovery overtime can be
captured without falling back to OTHER.
"""
from alembic import op

revision = "012"
down_revision = "011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DECLARE @constraint_name sysname;

    SELECT @constraint_name = cc.name
    FROM sys.check_constraints cc
    WHERE cc.parent_object_id = OBJECT_ID(N'dbo.ot_requests')
      AND cc.definition LIKE '%reason_code%'
      AND cc.definition LIKE '%MANPOWER_SHORTAGE%';

    IF @constraint_name IS NOT NULL
    BEGIN
        DECLARE @drop_sql nvarchar(max);
        SET @drop_sql = N'ALTER TABLE dbo.ot_requests DROP CONSTRAINT ' + QUOTENAME(@constraint_name);
        EXEC sp_executesql @drop_sql;
    END

    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints
        WHERE name = 'ck_ot_requests_reason_code'
          AND parent_object_id = OBJECT_ID(N'dbo.ot_requests')
    )
    BEGIN
        ALTER TABLE dbo.ot_requests
        ADD CONSTRAINT ck_ot_requests_reason_code
        CHECK (reason_code IN ('BACKLOG','AOG','SCHEDULE_PRESSURE','MANPOWER_SHORTAGE','OVERTIME','OTHER'));
    END
    """)


def downgrade() -> None:
    op.execute("""
    IF EXISTS (
        SELECT 1 FROM sys.check_constraints
        WHERE name = 'ck_ot_requests_reason_code'
          AND parent_object_id = OBJECT_ID(N'dbo.ot_requests')
    )
    BEGIN
        ALTER TABLE dbo.ot_requests DROP CONSTRAINT ck_ot_requests_reason_code;
    END

    ALTER TABLE dbo.ot_requests
    ADD CONSTRAINT ck_ot_requests_reason_code
    CHECK (reason_code IN ('BACKLOG','AOG','SCHEDULE_PRESSURE','MANPOWER_SHORTAGE','OTHER'));
    """)
