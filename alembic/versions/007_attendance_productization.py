"""007 Attendance productization

Adds shop-scoped roster rotation team metadata used by Phase 2 attendance
default roster generation.
"""
from alembic import op

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    IF COL_LENGTH('user_shop_access', 'attendance_team_code') IS NULL
    BEGIN
        ALTER TABLE user_shop_access ADD attendance_team_code NVARCHAR(1) NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('user_shop_access', 'attendance_team_code') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'ck_user_shop_access_attendance_team_code')
    BEGIN
        ALTER TABLE user_shop_access
            ADD CONSTRAINT ck_user_shop_access_attendance_team_code
            CHECK (attendance_team_code IS NULL OR attendance_team_code IN ('A','B','C','N'))
    END
    """)


def downgrade() -> None:
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'ck_user_shop_access_attendance_team_code')
    BEGIN
        ALTER TABLE user_shop_access DROP CONSTRAINT ck_user_shop_access_attendance_team_code
    END
    """)
    op.execute("""
    IF COL_LENGTH('user_shop_access', 'attendance_team_code') IS NOT NULL
    BEGIN
        ALTER TABLE user_shop_access DROP COLUMN attendance_team_code
    END
    """)
