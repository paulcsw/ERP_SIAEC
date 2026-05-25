"""009 RFO current-state foundation

Adds additive RFO event, check-in, issue, supervisor memo and current-state
tables for Aircraft Control and Workshop Floor without rewriting the legacy
task_items/task_snapshots compatibility layer.
"""
from alembic import op

revision = "009"
down_revision = "008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    IF OBJECT_ID('rfo_events', 'U') IS NULL
    BEGIN
        CREATE TABLE rfo_events (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_events_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            event_type NVARCHAR(30) NOT NULL,
            event_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_events_event_at DEFAULT GETUTCDATE(),
            actor_id BIGINT NULL
                CONSTRAINT fk_rfo_events_actor REFERENCES users(id) ON DELETE NO ACTION,
            shop_id BIGINT NULL
                CONSTRAINT fk_rfo_events_shop REFERENCES shops(id) ON DELETE NO ACTION,
            source NVARCHAR(40) NOT NULL
                CONSTRAINT df_rfo_events_source DEFAULT 'SERVICE',
            title NVARCHAR(200) NOT NULL,
            detail_json NVARCHAR(MAX) NULL,
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_events_created_at DEFAULT GETUTCDATE(),
            CONSTRAINT ck_rfo_events_type
                CHECK (event_type IN ('CHECKIN','NO_CHANGE','ISSUE','ISSUE_RESOLVED','TRANSFER','ASSIGNMENT','MEMO','MEETING'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_events_wp_at')
    BEGIN
        CREATE INDEX idx_rfo_events_wp_at ON rfo_events(work_package_id, event_at)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_events_type')
    BEGIN
        CREATE INDEX idx_rfo_events_type ON rfo_events(event_type)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_events_shop')
    BEGIN
        CREATE INDEX idx_rfo_events_shop ON rfo_events(shop_id)
    END
    """)

    op.execute("""
    IF OBJECT_ID('rfo_checkins', 'U') IS NULL
    BEGIN
        CREATE TABLE rfo_checkins (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_checkins_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            shop_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_checkins_shop REFERENCES shops(id) ON DELETE NO ACTION,
            checkin_date DATE NOT NULL,
            checked_by BIGINT NOT NULL
                CONSTRAINT fk_rfo_checkins_checked_by REFERENCES users(id) ON DELETE NO ACTION,
            checkin_type NVARCHAR(30) NOT NULL,
            status_after NVARCHAR(30) NOT NULL,
            issue_category NVARCHAR(50) NULL,
            short_note NVARCHAR(MAX) NULL,
            source NVARCHAR(40) NOT NULL
                CONSTRAINT df_rfo_checkins_source DEFAULT 'WORKSHOP_CHECKIN',
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_checkins_created_at DEFAULT GETUTCDATE(),
            CONSTRAINT ck_rfo_checkins_type
                CHECK (checkin_type IN ('NO_CHANGE','EXCEPTION','ISSUE','TRANSFER','MEETING'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_checkins_wp_date')
    BEGIN
        CREATE INDEX idx_rfo_checkins_wp_date ON rfo_checkins(work_package_id, checkin_date)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_checkins_shop_date')
    BEGIN
        CREATE INDEX idx_rfo_checkins_shop_date ON rfo_checkins(shop_id, checkin_date)
    END
    """)

    op.execute("""
    IF OBJECT_ID('rfo_issues', 'U') IS NULL
    BEGIN
        CREATE TABLE rfo_issues (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_issues_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            category NVARCHAR(50) NOT NULL,
            detail NVARCHAR(MAX) NOT NULL,
            severity NVARCHAR(20) NOT NULL,
            status NVARCHAR(20) NOT NULL
                CONSTRAINT df_rfo_issues_status DEFAULT 'OPEN',
            raised_by BIGINT NOT NULL
                CONSTRAINT fk_rfo_issues_raised_by REFERENCES users(id) ON DELETE NO ACTION,
            raised_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_issues_raised_at DEFAULT GETUTCDATE(),
            resolved_by BIGINT NULL
                CONSTRAINT fk_rfo_issues_resolved_by REFERENCES users(id) ON DELETE NO ACTION,
            resolved_at DATETIMEOFFSET NULL,
            resolution_note NVARCHAR(MAX) NULL,
            CONSTRAINT ck_rfo_issues_severity CHECK (severity IN ('LOW','MEDIUM','HIGH','CRITICAL')),
            CONSTRAINT ck_rfo_issues_status CHECK (status IN ('OPEN','RESOLVED','CANCELLED'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_issues_wp_status')
    BEGIN
        CREATE INDEX idx_rfo_issues_wp_status ON rfo_issues(work_package_id, status)
    END
    """)

    op.execute("""
    IF OBJECT_ID('supervisor_memos', 'U') IS NULL
    BEGIN
        CREATE TABLE supervisor_memos (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            source NVARCHAR(40) NOT NULL,
            sender_user_id BIGINT NULL
                CONSTRAINT fk_supervisor_memos_sender REFERENCES users(id) ON DELETE NO ACTION,
            raw_text NVARCHAR(MAX) NOT NULL,
            received_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_supervisor_memos_received_at DEFAULT GETUTCDATE(),
            parsed_status NVARCHAR(30) NOT NULL
                CONSTRAINT df_supervisor_memos_status DEFAULT 'PENDING',
            applied_by BIGINT NULL
                CONSTRAINT fk_supervisor_memos_applied_by REFERENCES users(id) ON DELETE NO ACTION,
            applied_at DATETIMEOFFSET NULL,
            CONSTRAINT ck_supervisor_memos_status
                CHECK (parsed_status IN ('PENDING','PARSED','UNMATCHED','APPLIED'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_supervisor_memos_sender')
    BEGIN
        CREATE INDEX idx_supervisor_memos_sender ON supervisor_memos(sender_user_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_supervisor_memos_received')
    BEGIN
        CREATE INDEX idx_supervisor_memos_received ON supervisor_memos(received_at)
    END
    """)

    op.execute("""
    IF OBJECT_ID('supervisor_memo_links', 'U') IS NULL
    BEGIN
        CREATE TABLE supervisor_memo_links (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            memo_id BIGINT NOT NULL
                CONSTRAINT fk_supervisor_memo_links_memo REFERENCES supervisor_memos(id) ON DELETE CASCADE,
            aircraft_id BIGINT NULL
                CONSTRAINT fk_supervisor_memo_links_aircraft REFERENCES aircraft(id) ON DELETE NO ACTION,
            work_package_id BIGINT NULL
                CONSTRAINT fk_supervisor_memo_links_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            detected_status NVARCHAR(30) NULL,
            detected_issue_category NVARCHAR(50) NULL,
            detected_transfer_to_shop_id BIGINT NULL
                CONSTRAINT fk_supervisor_memo_links_transfer_shop REFERENCES shops(id) ON DELETE NO ACTION,
            extracted_note NVARCHAR(MAX) NULL,
            confidence FLOAT NULL,
            applied_event_id BIGINT NULL
                CONSTRAINT fk_supervisor_memo_links_event REFERENCES rfo_events(id) ON DELETE NO ACTION
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_supervisor_memo_links_memo')
    BEGIN
        CREATE INDEX idx_supervisor_memo_links_memo ON supervisor_memo_links(memo_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_supervisor_memo_links_wp')
    BEGIN
        CREATE INDEX idx_supervisor_memo_links_wp ON supervisor_memo_links(work_package_id)
    END
    """)

    op.execute("""
    IF OBJECT_ID('rfo_current_state', 'U') IS NULL
    BEGIN
        CREATE TABLE rfo_current_state (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            work_package_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_current_state_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            aircraft_id BIGINT NOT NULL
                CONSTRAINT fk_rfo_current_state_aircraft REFERENCES aircraft(id) ON DELETE NO ACTION,
            current_shop_id BIGINT NULL
                CONSTRAINT fk_rfo_current_state_shop REFERENCES shops(id) ON DELETE NO ACTION,
            current_owner_user_id BIGINT NULL
                CONSTRAINT fk_rfo_current_state_owner REFERENCES users(id) ON DELETE NO ACTION,
            current_status NVARCHAR(30) NOT NULL,
            last_checkin_at DATETIMEOFFSET NULL,
            last_checkin_by BIGINT NULL
                CONSTRAINT fk_rfo_current_state_last_by REFERENCES users(id) ON DELETE NO ACTION,
            last_note NVARCHAR(MAX) NULL,
            open_issue_id BIGINT NULL
                CONSTRAINT fk_rfo_current_state_open_issue REFERENCES rfo_issues(id) ON DELETE NO ACTION,
            pending_transfer_id BIGINT NULL
                CONSTRAINT fk_rfo_current_state_transfer REFERENCES rfo_transfer_requests(id) ON DELETE NO ACTION,
            assigned_worker_summary NVARCHAR(MAX) NULL,
            update_staleness NVARCHAR(20) NOT NULL
                CONSTRAINT df_rfo_current_state_staleness DEFAULT 'NO_CHECKIN',
            rebuilt_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_rfo_current_state_rebuilt_at DEFAULT GETUTCDATE(),
            CONSTRAINT uq_rfo_current_state_wp UNIQUE (work_package_id),
            CONSTRAINT ck_rfo_current_state_staleness
                CHECK (update_staleness IN ('FRESH','STALE','NO_CHECKIN'))
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_current_state_shop')
    BEGIN
        CREATE INDEX idx_rfo_current_state_shop ON rfo_current_state(current_shop_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_rfo_current_state_staleness')
    BEGIN
        CREATE INDEX idx_rfo_current_state_staleness ON rfo_current_state(update_staleness)
    END
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS rfo_current_state")
    op.execute("DROP TABLE IF EXISTS supervisor_memo_links")
    op.execute("DROP TABLE IF EXISTS supervisor_memos")
    op.execute("DROP TABLE IF EXISTS rfo_issues")
    op.execute("DROP TABLE IF EXISTS rfo_checkins")
    op.execute("DROP TABLE IF EXISTS rfo_events")
