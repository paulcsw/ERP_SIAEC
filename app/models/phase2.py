"""Phase 2 background job and notification delivery tables."""
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Integer,
    Unicode,
    UnicodeText,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class BackgroundJobRun(Base):
    __tablename__ = "background_job_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_type: Mapped[str] = mapped_column(Unicode(80), nullable=False)
    status: Mapped[str] = mapped_column(Unicode(20), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    details_json: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    error: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(Unicode(80), nullable=False)
    channel: Mapped[str] = mapped_column(Unicode(20), nullable=False)
    recipient: Mapped[str | None] = mapped_column(Unicode(500), nullable=True)
    subject: Mapped[str | None] = mapped_column(Unicode(300), nullable=True)
    payload_json: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    status: Mapped[str] = mapped_column(Unicode(20), nullable=False, server_default=text("'PENDING'"))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    source_entity_type: Mapped[str | None] = mapped_column(Unicode(80), nullable=True)
    source_entity_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
