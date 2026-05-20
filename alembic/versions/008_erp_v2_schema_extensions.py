"""008 ERP v2 schema extensions

Adds the Step 1 RFO-centered schema extensions from the v2 implementation
plan while preserving the existing task snapshot compatibility layer.
"""
from alembic import op

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def _drop_default_constraint(table_name: str, column_name: str) -> None:
    op.execute(f"""
    DECLARE @constraint_name NVARCHAR(200)
    SELECT @constraint_name = dc.name
    FROM sys.default_constraints dc
    JOIN sys.columns c
      ON dc.parent_object_id = c.object_id
     AND dc.parent_column_id = c.column_id
    WHERE dc.parent_object_id = OBJECT_ID('{table_name}')
      AND c.name = '{column_name}'
    IF @constraint_name IS NOT NULL
    BEGIN
        EXEC('ALTER TABLE {table_name} DROP CONSTRAINT [' + @constraint_name + ']')
    END
    """)


def upgrade() -> None:
    # Shop hierarchy: CIS parent plus child workshop support.
    op.execute("""
    IF COL_LENGTH('shops', 'parent_shop_id') IS NULL
    BEGIN
        ALTER TABLE shops ADD parent_shop_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('shops', 'parent_shop_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_shops_parent_shop')
    BEGIN
        ALTER TABLE shops
            ADD CONSTRAINT fk_shops_parent_shop
            FOREIGN KEY (parent_shop_id) REFERENCES shops(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF COL_LENGTH('shops', 'is_lobby_visible') IS NULL
    BEGIN
        ALTER TABLE shops
            ADD is_lobby_visible BIT NOT NULL
                CONSTRAINT df_shops_is_lobby_visible DEFAULT 0
    END
    """)
    op.execute("""
    IF COL_LENGTH('shops', 'shop_level') IS NULL
    BEGIN
        ALTER TABLE shops
            ADD shop_level NVARCHAR(20) NOT NULL
                CONSTRAINT df_shops_shop_level DEFAULT 'WORKSHOP'
    END
    """)
    op.execute("""
    IF COL_LENGTH('shops', 'shop_level') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'ck_shops_shop_level')
    BEGIN
        ALTER TABLE shops
            ADD CONSTRAINT ck_shops_shop_level
            CHECK (shop_level IN ('PARENT','WORKSHOP'))
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_shops_parent')
    BEGIN
        CREATE INDEX idx_shops_parent ON shops(parent_shop_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_shops_lobby_visible')
    BEGIN
        CREATE INDEX idx_shops_lobby_visible ON shops(is_lobby_visible)
    END
    """)
    op.execute("""
    IF COL_LENGTH('shops', 'shop_level') IS NOT NULL
       AND COL_LENGTH('shops', 'is_lobby_visible') IS NOT NULL
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM shops WHERE code = 'CIS')
        BEGIN
            INSERT INTO shops (code, name, is_lobby_visible, shop_level)
            VALUES ('CIS', 'CIS', 1, 'PARENT')
        END

        UPDATE shops
        SET is_lobby_visible = 1,
            shop_level = 'PARENT',
            parent_shop_id = NULL
        WHERE code = 'CIS'

        DECLARE @cis_id BIGINT
        SELECT @cis_id = id FROM shops WHERE code = 'CIS'

        IF @cis_id IS NOT NULL
        BEGIN
            UPDATE shops
            SET parent_shop_id = @cis_id,
                is_lobby_visible = 0,
                shop_level = 'WORKSHOP'
            WHERE code IN ('FABRIC','FIBERGLASS','PAINTING','SHEETMETAL','GALLEY_LAV','GALLEY_LAVATORY')
              AND id <> @cis_id
        END
    END
    """)

    # RFO master fields on work_packages.
    op.execute("""
    IF COL_LENGTH('work_packages', 'monument') IS NULL
    BEGIN
        ALTER TABLE work_packages ADD monument NVARCHAR(100) NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('work_packages', 'revised_date') IS NULL
    BEGIN
        ALTER TABLE work_packages ADD revised_date DATE NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('work_packages', 'target_ops_return_date') IS NULL
    BEGIN
        ALTER TABLE work_packages ADD target_ops_return_date DATE NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('work_packages', 'current_shop_id') IS NULL
    BEGIN
        ALTER TABLE work_packages ADD current_shop_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('work_packages', 'current_shop_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_work_packages_current_shop')
    BEGIN
        ALTER TABLE work_packages
            ADD CONSTRAINT fk_work_packages_current_shop
            FOREIGN KEY (current_shop_id) REFERENCES shops(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF COL_LENGTH('work_packages', 'current_owner_user_id') IS NULL
    BEGIN
        ALTER TABLE work_packages ADD current_owner_user_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('work_packages', 'current_owner_user_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_work_packages_current_owner')
    BEGIN
        ALTER TABLE work_packages
            ADD CONSTRAINT fk_work_packages_current_owner
            FOREIGN KEY (current_owner_user_id) REFERENCES users(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_wp_current_shop')
    BEGIN
        CREATE INDEX idx_wp_current_shop ON work_packages(current_shop_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_wp_current_owner')
    BEGIN
        CREATE INDEX idx_wp_current_owner ON work_packages(current_owner_user_id)
    END
    """)

    op.execute("""
    IF OBJECT_ID('operational_periods', 'U') IS NULL
    BEGIN
        CREATE TABLE operational_periods (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            period_key NVARCHAR(7) NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            status NVARCHAR(20) NOT NULL
                CONSTRAINT df_operational_periods_status DEFAULT 'OPEN',
            is_current BIT NOT NULL
                CONSTRAINT df_operational_periods_is_current DEFAULT 0,
            close_preview_json NVARCHAR(MAX) NULL,
            locked_at DATETIMEOFFSET NULL,
            locked_by BIGINT NULL
                CONSTRAINT fk_operational_periods_locked_by
                REFERENCES users(id) ON DELETE NO ACTION,
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_operational_periods_created_at DEFAULT GETUTCDATE(),
            updated_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_operational_periods_updated_at DEFAULT GETUTCDATE(),
            CONSTRAINT uq_operational_periods_period_key UNIQUE (period_key),
            CONSTRAINT ck_operational_periods_status
                CHECK (status IN ('OPEN','CLOSING','LOCKED','ARCHIVED')),
            CONSTRAINT ck_operational_periods_dates CHECK (end_date >= start_date)
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_operational_periods_status')
    BEGIN
        CREATE INDEX idx_operational_periods_status ON operational_periods(status)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_operational_periods_current')
    BEGIN
        CREATE INDEX idx_operational_periods_current ON operational_periods(is_current)
    END
    """)

    op.execute("""
    IF OBJECT_ID('auth_identities', 'U') IS NULL
    BEGIN
        CREATE TABLE auth_identities (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            user_id BIGINT NOT NULL
                CONSTRAINT fk_auth_identities_user
                REFERENCES users(id) ON DELETE NO ACTION,
            provider NVARCHAR(20) NOT NULL
                CONSTRAINT df_auth_identities_provider DEFAULT 'LOCAL',
            login_id NVARCHAR(255) NOT NULL,
            password_hash NVARCHAR(500) NULL,
            password_reset_required BIT NOT NULL
                CONSTRAINT df_auth_identities_password_reset_required DEFAULT 0,
            failed_attempts INT NOT NULL
                CONSTRAINT df_auth_identities_failed_attempts DEFAULT 0,
            locked_until DATETIMEOFFSET NULL,
            last_login_at DATETIMEOFFSET NULL,
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_auth_identities_created_at DEFAULT GETUTCDATE(),
            updated_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_auth_identities_updated_at DEFAULT GETUTCDATE(),
            CONSTRAINT ck_auth_identities_provider CHECK (provider IN ('LOCAL','AZURE')),
            CONSTRAINT ck_auth_identities_attempts CHECK (failed_attempts >= 0),
            CONSTRAINT uq_auth_provider_login UNIQUE (provider, login_id),
            CONSTRAINT uq_auth_user_provider UNIQUE (user_id, provider)
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_auth_identities_user')
    BEGIN
        CREATE INDEX idx_auth_identities_user ON auth_identities(user_id)
    END
    """)

    op.execute("""
    IF OBJECT_ID('rfo_shop_visits', 'U') IS NULL
    BEGIN
        CREATE TABLE rfo_shop_visits (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_shop_visits_work_package
                REFERENCES work_packages(id) ON DELETE NO ACTION,
            shop_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_shop_visits_shop
                REFERENCES shops(id) ON DELETE NO ACTION,
            from_shop_id BIGINT NULL
                CONSTRAINT fk_rfo_shop_visits_from_shop
                REFERENCES shops(id) ON DELETE NO ACTION,
            owner_user_id BIGINT NULL
                CONSTRAINT fk_rfo_shop_visits_owner
                REFERENCES users(id) ON DELETE NO ACTION,
            accepted_at DATETIMEOFFSET NULL,
            accepted_by BIGINT NULL
                CONSTRAINT fk_rfo_shop_visits_accepted_by
                REFERENCES users(id) ON DELETE NO ACTION,
            completed_at DATETIMEOFFSET NULL,
            completed_by BIGINT NULL
                CONSTRAINT fk_rfo_shop_visits_completed_by
                REFERENCES users(id) ON DELETE NO ACTION,
            status NVARCHAR(20) NOT NULL
                CONSTRAINT df_rfo_shop_visits_status DEFAULT 'ACTIVE',
            note NVARCHAR(MAX) NULL,
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_shop_visits_created_at DEFAULT GETUTCDATE(),
            created_by BIGINT NULL
                CONSTRAINT fk_rfo_shop_visits_created_by
                REFERENCES users(id) ON DELETE NO ACTION,
            CONSTRAINT ck_rfo_shop_visits_status
                CHECK (status IN ('ACTIVE','COMPLETED','CANCELLED'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_shop_visits_wp')
    BEGIN
        CREATE INDEX idx_rfo_shop_visits_wp ON rfo_shop_visits(work_package_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_shop_visits_shop_status')
    BEGIN
        CREATE INDEX idx_rfo_shop_visits_shop_status ON rfo_shop_visits(shop_id, status)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_shop_visits_owner')
    BEGIN
        CREATE INDEX idx_rfo_shop_visits_owner ON rfo_shop_visits(owner_user_id)
    END
    """)

    op.execute("""
    IF OBJECT_ID('rfo_transfer_requests', 'U') IS NULL
    BEGIN
        CREATE TABLE rfo_transfer_requests (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_transfer_requests_work_package
                REFERENCES work_packages(id) ON DELETE NO ACTION,
            source_visit_id BIGINT NULL
                CONSTRAINT fk_rfo_transfer_requests_source_visit
                REFERENCES rfo_shop_visits(id) ON DELETE NO ACTION,
            from_shop_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_transfer_requests_from_shop
                REFERENCES shops(id) ON DELETE NO ACTION,
            to_shop_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_transfer_requests_to_shop
                REFERENCES shops(id) ON DELETE NO ACTION,
            requested_by BIGINT NOT NULL
                CONSTRAINT fk_rfo_transfer_requests_requested_by
                REFERENCES users(id) ON DELETE NO ACTION,
            requested_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_transfer_requests_requested_at DEFAULT GETUTCDATE(),
            completed_at DATETIMEOFFSET NULL,
            work_done_summary NVARCHAR(MAX) NOT NULL,
            receiver_note NVARCHAR(MAX) NULL,
            status NVARCHAR(20) NOT NULL
                CONSTRAINT df_rfo_transfer_requests_status DEFAULT 'PENDING',
            accepted_by BIGINT NULL
                CONSTRAINT fk_rfo_transfer_requests_accepted_by
                REFERENCES users(id) ON DELETE NO ACTION,
            accepted_at DATETIMEOFFSET NULL,
            rejected_by BIGINT NULL
                CONSTRAINT fk_rfo_transfer_requests_rejected_by
                REFERENCES users(id) ON DELETE NO ACTION,
            rejected_at DATETIMEOFFSET NULL,
            rejection_reason NVARCHAR(MAX) NULL,
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_transfer_requests_created_at DEFAULT GETUTCDATE(),
            updated_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_transfer_requests_updated_at DEFAULT GETUTCDATE(),
            CONSTRAINT ck_rfo_transfer_requests_status
                CHECK (status IN ('PENDING','ACCEPTED','REJECTED','CANCELLED'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_transfer_requests_wp_status')
    BEGIN
        CREATE INDEX idx_rfo_transfer_requests_wp_status
            ON rfo_transfer_requests(work_package_id, status)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_transfer_requests_to_shop_status')
    BEGIN
        CREATE INDEX idx_rfo_transfer_requests_to_shop_status
            ON rfo_transfer_requests(to_shop_id, status)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_transfer_requests_from_shop')
    BEGIN
        CREATE INDEX idx_rfo_transfer_requests_from_shop
            ON rfo_transfer_requests(from_shop_id)
    END
    """)

    op.execute("""
    IF COL_LENGTH('task_items', 'rfo_shop_visit_id') IS NULL
    BEGIN
        ALTER TABLE task_items ADD rfo_shop_visit_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_items', 'rfo_shop_visit_id') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_task_items_rfo_shop_visit')
    BEGIN
        ALTER TABLE task_items
            ADD CONSTRAINT fk_task_items_rfo_shop_visit
            FOREIGN KEY (rfo_shop_visit_id) REFERENCES rfo_shop_visits(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_taskitem_rfo_shop_visit')
    BEGIN
        CREATE INDEX idx_taskitem_rfo_shop_visit
            ON task_items(rfo_shop_visit_id)
            WHERE rfo_shop_visit_id IS NOT NULL
    END
    """)

    op.execute("""
    IF COL_LENGTH('task_snapshots', 'issue_category') IS NULL
    BEGIN
        ALTER TABLE task_snapshots ADD issue_category NVARCHAR(20) NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_snapshots', 'issue_detail') IS NULL
    BEGIN
        ALTER TABLE task_snapshots ADD issue_detail NVARCHAR(MAX) NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_snapshots', 'issue_category') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'ck_task_snapshots_issue_category')
    BEGIN
        ALTER TABLE task_snapshots
            ADD CONSTRAINT ck_task_snapshots_issue_category
            CHECK (issue_category IS NULL OR issue_category IN ('MATERIAL','PAPER_WORKS'))
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_snap_issue_category')
    BEGIN
        CREATE INDEX idx_snap_issue_category ON task_snapshots(issue_category)
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_snapshots', 'issue_detail') IS NOT NULL
    BEGIN
        UPDATE task_snapshots
        SET issue_detail = critical_issue
        WHERE issue_detail IS NULL
          AND critical_issue IS NOT NULL
    END
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_snap_issue_category ON task_snapshots")
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'ck_task_snapshots_issue_category')
    BEGIN
        ALTER TABLE task_snapshots DROP CONSTRAINT ck_task_snapshots_issue_category
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_snapshots', 'issue_detail') IS NOT NULL
    BEGIN
        ALTER TABLE task_snapshots DROP COLUMN issue_detail
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_snapshots', 'issue_category') IS NOT NULL
    BEGIN
        ALTER TABLE task_snapshots DROP COLUMN issue_category
    END
    """)

    op.execute("DROP INDEX IF EXISTS idx_taskitem_rfo_shop_visit ON task_items")
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_task_items_rfo_shop_visit')
    BEGIN
        ALTER TABLE task_items DROP CONSTRAINT fk_task_items_rfo_shop_visit
    END
    """)
    op.execute("""
    IF COL_LENGTH('task_items', 'rfo_shop_visit_id') IS NOT NULL
    BEGIN
        ALTER TABLE task_items DROP COLUMN rfo_shop_visit_id
    END
    """)

    op.execute("DROP TABLE IF EXISTS rfo_transfer_requests")
    op.execute("DROP TABLE IF EXISTS rfo_shop_visits")
    op.execute("DROP TABLE IF EXISTS auth_identities")
    op.execute("DROP TABLE IF EXISTS operational_periods")

    op.execute("DROP INDEX IF EXISTS idx_wp_current_owner ON work_packages")
    op.execute("DROP INDEX IF EXISTS idx_wp_current_shop ON work_packages")
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_work_packages_current_owner')
    BEGIN
        ALTER TABLE work_packages DROP CONSTRAINT fk_work_packages_current_owner
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_work_packages_current_shop')
    BEGIN
        ALTER TABLE work_packages DROP CONSTRAINT fk_work_packages_current_shop
    END
    """)
    for column_name in (
        "current_owner_user_id",
        "current_shop_id",
        "target_ops_return_date",
        "revised_date",
        "monument",
    ):
        op.execute(f"""
        IF COL_LENGTH('work_packages', '{column_name}') IS NOT NULL
        BEGIN
            ALTER TABLE work_packages DROP COLUMN {column_name}
        END
        """)

    op.execute("DROP INDEX IF EXISTS idx_shops_lobby_visible ON shops")
    op.execute("DROP INDEX IF EXISTS idx_shops_parent ON shops")
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'ck_shops_shop_level')
    BEGIN
        ALTER TABLE shops DROP CONSTRAINT ck_shops_shop_level
    END
    """)
    op.execute("""
    IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'fk_shops_parent_shop')
    BEGIN
        ALTER TABLE shops DROP CONSTRAINT fk_shops_parent_shop
    END
    """)
    _drop_default_constraint("shops", "shop_level")
    _drop_default_constraint("shops", "is_lobby_visible")
    op.execute("""
    IF COL_LENGTH('shops', 'shop_level') IS NOT NULL
    BEGIN
        ALTER TABLE shops DROP COLUMN shop_level
    END
    """)
    op.execute("""
    IF COL_LENGTH('shops', 'is_lobby_visible') IS NOT NULL
    BEGIN
        ALTER TABLE shops DROP COLUMN is_lobby_visible
    END
    """)
    op.execute("""
    IF COL_LENGTH('shops', 'parent_shop_id') IS NOT NULL
    BEGIN
        ALTER TABLE shops DROP COLUMN parent_shop_id
    END
    """)
