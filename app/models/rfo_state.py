"""RFO current-state, event, check-in and supervisor memo models."""
from __future__ import annotations

from datetime import date as _date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    UniqueConstraint,
    Unicode,
    UnicodeText,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base


class RfoEvent(Base):
    __tablename__ = "rfo_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    work_package_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("work_packages.id", ondelete="NO ACTION"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(Unicode(30), nullable=False)
    event_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    actor_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    shop_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=True
    )
    source: Mapped[str] = mapped_column(
        Unicode(40), nullable=False, server_default=text("'SERVICE'")
    )
    title: Mapped[str] = mapped_column(Unicode(200), nullable=False)
    detail_json: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )

    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])
    shop = relationship("Shop", foreign_keys=[shop_id])

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('CHECKIN','NO_CHANGE','ISSUE','ISSUE_RESOLVED','TRANSFER','ASSIGNMENT','MEMO','MEETING')",
            name="ck_rfo_events_type",
        ),
        Index("idx_rfo_events_wp_at", "work_package_id", "event_at"),
        Index("idx_rfo_events_type", "event_type"),
        Index("idx_rfo_events_shop", "shop_id"),
    )


class RfoCheckin(Base):
    __tablename__ = "rfo_checkins"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    work_package_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("work_packages.id", ondelete="NO ACTION"), nullable=False
    )
    shop_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=False
    )
    checkin_date: Mapped[_date] = mapped_column(Date, nullable=False)
    checked_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    checkin_type: Mapped[str] = mapped_column(Unicode(30), nullable=False)
    status_after: Mapped[str] = mapped_column(Unicode(30), nullable=False)
    issue_category: Mapped[str | None] = mapped_column(Unicode(50), nullable=True)
    short_note: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    source: Mapped[str] = mapped_column(
        Unicode(40), nullable=False, server_default=text("'WORKSHOP_CHECKIN'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )

    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])
    shop = relationship("Shop", foreign_keys=[shop_id])

    __table_args__ = (
        CheckConstraint(
            "checkin_type IN ('NO_CHANGE','EXCEPTION','ISSUE','TRANSFER','MEETING')",
            name="ck_rfo_checkins_type",
        ),
        Index("idx_rfo_checkins_wp_date", "work_package_id", "checkin_date"),
        Index("idx_rfo_checkins_shop_date", "shop_id", "checkin_date"),
    )


class RfoIssue(Base):
    __tablename__ = "rfo_issues"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    work_package_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("work_packages.id", ondelete="NO ACTION"), nullable=False
    )
    category: Mapped[str] = mapped_column(Unicode(50), nullable=False)
    detail: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    severity: Mapped[str] = mapped_column(Unicode(20), nullable=False)
    status: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'OPEN'")
    )
    raised_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    raised_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    resolved_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)

    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])

    __table_args__ = (
        CheckConstraint(
            "severity IN ('LOW','MEDIUM','HIGH','CRITICAL')",
            name="ck_rfo_issues_severity",
        ),
        CheckConstraint(
            "status IN ('OPEN','RESOLVED','CANCELLED')",
            name="ck_rfo_issues_status",
        ),
        Index("idx_rfo_issues_wp_status", "work_package_id", "status"),
    )


class SupervisorMemo(Base):
    __tablename__ = "supervisor_memos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(Unicode(40), nullable=False)
    sender_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    raw_text: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    parsed_status: Mapped[str] = mapped_column(
        Unicode(30), nullable=False, server_default=text("'PENDING'")
    )
    applied_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "parsed_status IN ('PENDING','PARSED','UNMATCHED','APPLIED')",
            name="ck_supervisor_memos_status",
        ),
        Index("idx_supervisor_memos_sender", "sender_user_id"),
        Index("idx_supervisor_memos_received", "received_at"),
    )


class SupervisorMemoLink(Base):
    __tablename__ = "supervisor_memo_links"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    memo_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("supervisor_memos.id", ondelete="CASCADE"), nullable=False
    )
    aircraft_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("aircraft.id", ondelete="NO ACTION"), nullable=True
    )
    work_package_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("work_packages.id", ondelete="NO ACTION"), nullable=True
    )
    detected_status: Mapped[str | None] = mapped_column(Unicode(30), nullable=True)
    detected_issue_category: Mapped[str | None] = mapped_column(Unicode(50), nullable=True)
    detected_transfer_to_shop_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=True
    )
    extracted_note: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    applied_event_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("rfo_events.id", ondelete="NO ACTION"), nullable=True
    )

    memo = relationship("SupervisorMemo", foreign_keys=[memo_id])
    event = relationship("RfoEvent", foreign_keys=[applied_event_id])

    __table_args__ = (
        Index("idx_supervisor_memo_links_memo", "memo_id"),
        Index("idx_supervisor_memo_links_wp", "work_package_id"),
    )


class RfoCurrentState(Base):
    __tablename__ = "rfo_current_state"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    work_package_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("work_packages.id", ondelete="NO ACTION"), nullable=False
    )
    aircraft_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("aircraft.id", ondelete="NO ACTION"), nullable=False
    )
    current_shop_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=True
    )
    current_owner_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    current_status: Mapped[str] = mapped_column(Unicode(30), nullable=False)
    last_checkin_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checkin_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    last_note: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    open_issue_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("rfo_issues.id", ondelete="NO ACTION"), nullable=True
    )
    pending_transfer_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("rfo_transfer_requests.id", ondelete="NO ACTION"), nullable=True
    )
    assigned_worker_summary: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    update_staleness: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'NO_CHECKIN'")
    )
    rebuilt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )

    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])
    open_issue = relationship("RfoIssue", foreign_keys=[open_issue_id])

    __table_args__ = (
        UniqueConstraint("work_package_id", name="uq_rfo_current_state_wp"),
        CheckConstraint(
            "update_staleness IN ('FRESH','STALE','NO_CHECKIN')",
            name="ck_rfo_current_state_staleness",
        ),
        Index("idx_rfo_current_state_shop", "current_shop_id"),
        Index("idx_rfo_current_state_staleness", "update_staleness"),
    )
