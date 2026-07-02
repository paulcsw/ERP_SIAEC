"""Meeting console models for Aircraft Control."""
from datetime import date as _date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Unicode,
    UnicodeText,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base


class MeetingSession(Base):
    __tablename__ = "meeting_sessions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    parent_shop_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=True
    )
    meeting_date: Mapped[_date] = mapped_column(Date, nullable=False)
    period_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("operational_periods.id", ondelete="NO ACTION"), nullable=True
    )
    started_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    closed_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    summary: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)

    parent_shop = relationship("Shop", foreign_keys=[parent_shop_id])

    __table_args__ = (
        Index("idx_meeting_sessions_date", "meeting_date"),
        Index("idx_meeting_sessions_parent", "parent_shop_id"),
    )


class MeetingDecision(Base):
    __tablename__ = "meeting_decisions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False
    )
    work_package_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("work_packages.id", ondelete="NO ACTION"), nullable=False
    )
    decision_type: Mapped[str] = mapped_column(Unicode(40), nullable=False)
    before_json: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    after_json: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    decided_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    correction_reason: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)

    meeting = relationship("MeetingSession", foreign_keys=[meeting_id])
    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])

    __table_args__ = (
        Index("idx_meeting_decisions_meeting", "meeting_id"),
        Index("idx_meeting_decisions_wp", "work_package_id"),
        Index("idx_meeting_decisions_type", "decision_type"),
    )


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("meeting_sessions.id", ondelete="CASCADE"), nullable=False
    )
    work_package_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("work_packages.id", ondelete="NO ACTION"), nullable=False
    )
    owner_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    title: Mapped[str] = mapped_column(Unicode(200), nullable=False)
    due_date: Mapped[_date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'OPEN'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    meeting = relationship("MeetingSession", foreign_keys=[meeting_id])
    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])
    owner = relationship("User", foreign_keys=[owner_user_id])

    __table_args__ = (
        CheckConstraint(
            "status IN ('OPEN','CLOSED','CANCELLED')",
            name="ck_action_items_status",
        ),
        Index("idx_action_items_meeting", "meeting_id"),
        Index("idx_action_items_wp", "work_package_id"),
        Index("idx_action_items_owner_status", "owner_user_id", "status"),
    )
