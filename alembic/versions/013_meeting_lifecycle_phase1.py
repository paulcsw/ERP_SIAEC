"""013 meeting lifecycle phase 1

Adds the immediate meeting lifecycle fields and persistent meeting notes table
needed by the Aircraft Control meeting workflow.
"""
from alembic import op

revision = "013"
down_revision = "012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'status') IS NULL
    BEGIN
        ALTER TABLE meeting_sessions
        ADD status VARCHAR(20) NOT NULL
            CONSTRAINT df_meeting_sessions_status DEFAULT 'draft'
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'prepared_by') IS NULL
    BEGIN
        ALTER TABLE meeting_sessions ADD prepared_by BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'prepared_at') IS NULL
    BEGIN
        ALTER TABLE meeting_sessions ADD prepared_at DATETIMEOFFSET NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'sent_at') IS NULL
    BEGIN
        ALTER TABLE meeting_sessions ADD sent_at DATETIMEOFFSET NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'chair_id') IS NULL
    BEGIN
        ALTER TABLE meeting_sessions ADD chair_id BIGINT NULL
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'summary_distributed_at') IS NULL
    BEGIN
        ALTER TABLE meeting_sessions ADD summary_distributed_at DATETIMEOFFSET NULL
    END
    """)

    op.execute("""
    UPDATE meeting_sessions
    SET status = CASE
        WHEN closed_at IS NOT NULL THEN 'closed'
        WHEN started_at IS NOT NULL AND closed_at IS NULL THEN 'in_progress'
        ELSE 'draft'
    END
    WHERE status IS NULL OR status = 'draft'
    """)

    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.foreign_keys
        WHERE name = 'fk_meeting_sessions_prepared_by'
    )
    BEGIN
        ALTER TABLE meeting_sessions
        ADD CONSTRAINT fk_meeting_sessions_prepared_by
        FOREIGN KEY (prepared_by) REFERENCES users(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.foreign_keys
        WHERE name = 'fk_meeting_sessions_chair'
    )
    BEGIN
        ALTER TABLE meeting_sessions
        ADD CONSTRAINT fk_meeting_sessions_chair
        FOREIGN KEY (chair_id) REFERENCES users(id) ON DELETE NO ACTION
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.check_constraints
        WHERE name = 'ck_meeting_sessions_status'
    )
    BEGIN
        ALTER TABLE meeting_sessions
        ADD CONSTRAINT ck_meeting_sessions_status
        CHECK (status IN ('draft','sent','in_progress','closed'))
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'idx_meeting_sessions_status'
          AND object_id = OBJECT_ID('meeting_sessions')
    )
    BEGIN
        CREATE INDEX idx_meeting_sessions_status ON meeting_sessions(status)
    END
    """)

    op.execute("""
    IF OBJECT_ID('meeting_notes', 'U') IS NULL
    BEGIN
        CREATE TABLE meeting_notes (
            id BIGINT IDENTITY(1,1) PRIMARY KEY,
            meeting_id BIGINT NOT NULL
                CONSTRAINT fk_meeting_notes_meeting REFERENCES meeting_sessions(id) ON DELETE CASCADE,
            work_package_id BIGINT NULL
                CONSTRAINT fk_meeting_notes_wp REFERENCES work_packages(id) ON DELETE NO ACTION,
            note_text NVARCHAR(MAX) NOT NULL,
            captured_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_meeting_notes_captured_at DEFAULT GETUTCDATE(),
            author_id BIGINT NULL
                CONSTRAINT fk_meeting_notes_author REFERENCES users(id) ON DELETE NO ACTION,
            created_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_meeting_notes_created_at DEFAULT GETUTCDATE(),
            updated_at DATETIMEOFFSET NOT NULL
                CONSTRAINT df_meeting_notes_updated_at DEFAULT GETUTCDATE()
        )
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'idx_meeting_notes_meeting'
          AND object_id = OBJECT_ID('meeting_notes')
    )
    BEGIN
        CREATE INDEX idx_meeting_notes_meeting ON meeting_notes(meeting_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'idx_meeting_notes_work_package'
          AND object_id = OBJECT_ID('meeting_notes')
    )
    BEGIN
        CREATE INDEX idx_meeting_notes_work_package ON meeting_notes(work_package_id)
    END
    """)
    op.execute("""
    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'idx_meeting_notes_captured_at'
          AND object_id = OBJECT_ID('meeting_notes')
    )
    BEGIN
        CREATE INDEX idx_meeting_notes_captured_at ON meeting_notes(captured_at)
    END
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS meeting_notes")

    op.execute("""
    IF EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'idx_meeting_sessions_status'
          AND object_id = OBJECT_ID('meeting_sessions')
    )
    BEGIN
        DROP INDEX idx_meeting_sessions_status ON meeting_sessions
    END
    """)
    op.execute("""
    IF EXISTS (
        SELECT 1 FROM sys.check_constraints
        WHERE name = 'ck_meeting_sessions_status'
    )
    BEGIN
        ALTER TABLE meeting_sessions DROP CONSTRAINT ck_meeting_sessions_status
    END
    """)
    op.execute("""
    IF EXISTS (
        SELECT 1 FROM sys.foreign_keys
        WHERE name = 'fk_meeting_sessions_chair'
    )
    BEGIN
        ALTER TABLE meeting_sessions DROP CONSTRAINT fk_meeting_sessions_chair
    END
    """)
    op.execute("""
    IF EXISTS (
        SELECT 1 FROM sys.foreign_keys
        WHERE name = 'fk_meeting_sessions_prepared_by'
    )
    BEGIN
        ALTER TABLE meeting_sessions DROP CONSTRAINT fk_meeting_sessions_prepared_by
    END
    """)
    op.execute("""
    IF EXISTS (
        SELECT 1 FROM sys.default_constraints
        WHERE name = 'df_meeting_sessions_status'
    )
    BEGIN
        ALTER TABLE meeting_sessions DROP CONSTRAINT df_meeting_sessions_status
    END
    """)

    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'summary_distributed_at') IS NOT NULL
    BEGIN
        ALTER TABLE meeting_sessions DROP COLUMN summary_distributed_at
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'chair_id') IS NOT NULL
    BEGIN
        ALTER TABLE meeting_sessions DROP COLUMN chair_id
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'sent_at') IS NOT NULL
    BEGIN
        ALTER TABLE meeting_sessions DROP COLUMN sent_at
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'prepared_at') IS NOT NULL
    BEGIN
        ALTER TABLE meeting_sessions DROP COLUMN prepared_at
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'prepared_by') IS NOT NULL
    BEGIN
        ALTER TABLE meeting_sessions DROP COLUMN prepared_by
    END
    """)
    op.execute("""
    IF COL_LENGTH('meeting_sessions', 'status') IS NOT NULL
    BEGIN
        ALTER TABLE meeting_sessions DROP COLUMN status
    END
    """)
