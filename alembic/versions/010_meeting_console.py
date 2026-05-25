"""010 meeting console

Adds additive Aircraft Control meeting session, decision and action item
tables without changing the task compatibility layer.
"""
from alembic import op

revision = "010"
down_revision = "009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    IF OBJECT_ID('meeting_sessions', 'U') IS NULL
    BEGIN
        CREATE TABLE meeting_sessions (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            parent_shop_id BIGINT NULL
                CONSTRAINT fk_meeting_sessions_parent_shop REFERENCES shops(id) ON DELETE NO ACTION,
            meeting_date DATE NOT NULL,
            period_id BIGINT NULL
                CONSTRAINT fk_meeting_sessions_period REFERENCES operational_periods(id) ON DELETE NO ACTION,
            started_by BIGINT NOT NULL
                CONSTRAINT fk_meeting_sessions_started_by REFERENCES users(id) ON DELETE NO ACTION,
            started_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_meeting_sessions_started_at DEFAULT GETUTCDATE(),
            closed_by BIGINT NULL
                CONSTRAINT fk_meeting_sessions_closed_by REFERENCES users(id) ON DELETE NO ACTION,
            closed_at DATETIMEOFFSET NULL,
            summary NVARCHAR(MAX) NULL
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_meeting_sessions_date')
    BEGIN
        CREATE INDEX idx_meeting_sessions_date ON meeting_sessions(meeting_date)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_meeting_sessions_parent')
    BEGIN
        CREATE INDEX idx_meeting_sessions_parent ON meeting_sessions(parent_shop_id)
    END
    """)

    op.execute("""
    IF OBJECT_ID('meeting_decisions', 'U') IS NULL
    BEGIN
        CREATE TABLE meeting_decisions (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            meeting_id BIGINT NOT NULL
                CONSTRAINT fk_meeting_decisions_meeting REFERENCES meeting_sessions(id) ON DELETE CASCADE,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_meeting_decisions_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            decision_type NVARCHAR(40) NOT NULL,
            before_json NVARCHAR(MAX) NULL,
            after_json NVARCHAR(MAX) NULL,
            decided_by BIGINT NOT NULL
                CONSTRAINT fk_meeting_decisions_decided_by REFERENCES users(id) ON DELETE NO ACTION,
            decided_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_meeting_decisions_decided_at DEFAULT GETUTCDATE(),
            correction_reason NVARCHAR(MAX) NULL
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_meeting_decisions_meeting')
    BEGIN
        CREATE INDEX idx_meeting_decisions_meeting ON meeting_decisions(meeting_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_meeting_decisions_wp')
    BEGIN
        CREATE INDEX idx_meeting_decisions_wp ON meeting_decisions(work_package_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_meeting_decisions_type')
    BEGIN
        CREATE INDEX idx_meeting_decisions_type ON meeting_decisions(decision_type)
    END
    """)

    op.execute("""
    IF OBJECT_ID('action_items', 'U') IS NULL
    BEGIN
        CREATE TABLE action_items (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            meeting_id BIGINT NOT NULL
                CONSTRAINT fk_action_items_meeting REFERENCES meeting_sessions(id) ON DELETE CASCADE,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_action_items_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            owner_user_id BIGINT NOT NULL
                CONSTRAINT fk_action_items_owner REFERENCES users(id) ON DELETE NO ACTION,
            title NVARCHAR(200) NOT NULL,
            due_date DATE NULL,
            status NVARCHAR(20) NOT NULL
                CONSTRAINT df_action_items_status DEFAULT 'OPEN',
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_action_items_created_at DEFAULT GETUTCDATE(),
            closed_at DATETIMEOFFSET NULL,
            CONSTRAINT ck_action_items_status
                CHECK (status IN ('OPEN','CLOSED','CANCELLED'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_action_items_meeting')
    BEGIN
        CREATE INDEX idx_action_items_meeting ON action_items(meeting_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_action_items_wp')
    BEGIN
        CREATE INDEX idx_action_items_wp ON action_items(work_package_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_action_items_owner_status')
    BEGIN
        CREATE INDEX idx_action_items_owner_status ON action_items(owner_user_id, status)
    END
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS action_items")
    op.execute("DROP TABLE IF EXISTS meeting_decisions")
    op.execute("DROP TABLE IF EXISTS meeting_sessions")
