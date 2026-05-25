"""011 workshop floor integration

Adds optional assignment context columns used by the P6 Workshop Floor
integration without removing the existing DailyAssignment compatibility fields.
"""
from alembic import op

revision = "011"
down_revision = "010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'work_package_id') IS NULL
    BEGIN
        ALTER TABLE daily_assignments ADD work_package_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'rfo_shop_visit_id') IS NULL
    BEGIN
        ALTER TABLE daily_assignments ADD rfo_shop_visit_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'shop_id') IS NULL
    BEGIN
        ALTER TABLE daily_assignments ADD shop_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'assignment_status') IS NULL
    BEGIN
        ALTER TABLE daily_assignments
        ADD assignment_status NVARCHAR(20) NOT NULL
            CONSTRAINT df_daily_assignments_assignment_status DEFAULT 'ASSIGNED'
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.foreign_keys
        WHERE name = 'fk_daily_assignments_work_package'
    )
    BEGIN
        ALTER TABLE daily_assignments
        ADD CONSTRAINT fk_daily_assignments_work_package
        FOREIGN KEY (work_package_id) REFERENCES work_packages(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.foreign_keys
        WHERE name = 'fk_daily_assignments_rfo_shop_visit'
    )
    BEGIN
        ALTER TABLE daily_assignments
        ADD CONSTRAINT fk_daily_assignments_rfo_shop_visit
        FOREIGN KEY (rfo_shop_visit_id) REFERENCES rfo_shop_visits(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.foreign_keys
        WHERE name = 'fk_daily_assignments_shop'
    )
    BEGIN
        ALTER TABLE daily_assignments
        ADD CONSTRAINT fk_daily_assignments_shop
        FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints
        WHERE name = 'ck_daily_assignments_status'
    )
    BEGIN
        ALTER TABLE daily_assignments
        ADD CONSTRAINT ck_daily_assignments_status
        CHECK (assignment_status IN ('ASSIGNED','CARRIED_FORWARD','KEPT_WITH_WARNING','REASSIGNED','CANCELLED'))
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_daily_assignments_wp_date')
    BEGIN
        CREATE INDEX idx_daily_assignments_wp_date ON daily_assignments(work_package_id, date)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_daily_assignments_shop_date')
    BEGIN
        CREATE INDEX idx_daily_assignments_shop_date ON daily_assignments(shop_id, date)
    END
    """)


def downgrade() -> None:
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_daily_assignments_shop_date')
    BEGIN
        DROP INDEX idx_daily_assignments_shop_date ON daily_assignments
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_daily_assignments_wp_date')
    BEGIN
        DROP INDEX idx_daily_assignments_wp_date ON daily_assignments
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'ck_daily_assignments_status')
    BEGIN
        ALTER TABLE daily_assignments DROP CONSTRAINT ck_daily_assignments_status
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_daily_assignments_shop')
    BEGIN
        ALTER TABLE daily_assignments DROP CONSTRAINT fk_daily_assignments_shop
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_daily_assignments_rfo_shop_visit')
    BEGIN
        ALTER TABLE daily_assignments DROP CONSTRAINT fk_daily_assignments_rfo_shop_visit
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_daily_assignments_work_package')
    BEGIN
        ALTER TABLE daily_assignments DROP CONSTRAINT fk_daily_assignments_work_package
    END
    """)
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'assignment_status') IS NOT NULL
    BEGIN
        ALTER TABLE daily_assignments DROP CONSTRAINT df_daily_assignments_assignment_status
        ALTER TABLE daily_assignments DROP COLUMN assignment_status
    END
    """)
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'shop_id') IS NOT NULL
    BEGIN
        ALTER TABLE daily_assignments DROP COLUMN shop_id
    END
    """)
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'rfo_shop_visit_id') IS NOT NULL
    BEGIN
        ALTER TABLE daily_assignments DROP COLUMN rfo_shop_visit_id
    END
    """)
    op.execute("""
    IF COL_LENGTH('daily_assignments', 'work_package_id') IS NOT NULL
    BEGIN
        ALTER TABLE daily_assignments DROP COLUMN work_package_id
    END
    """)
