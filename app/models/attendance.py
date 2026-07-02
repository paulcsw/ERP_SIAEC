"""Phase 2 attendance tables."""
from datetime import date as _date, datetime, time as _time

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Time,
    Unicode,
    UnicodeText,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class ShiftTemplate(Base):
    __tablename__ = "shift_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(Unicode(20), nullable=False, unique=True)
    start_time: Mapped[_time] = mapped_column(Time, nullable=False)
    end_time: Mapped[_time] = mapped_column(Time, nullable=False)
    paid_break_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("60")
    )


class ShiftAssignment(Base):
    __tablename__ = "shift_assignments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    shift_template_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("shift_templates.id", ondelete="NO ACTION"),
        nullable=False,
    )
    date: Mapped[_date] = mapped_column("date", Date, nullable=False)
    team_code: Mapped[str | None] = mapped_column(Unicode(50), nullable=True)
    source: Mapped[str | None] = mapped_column(
        Unicode(20), nullable=True, server_default=text("'IMPORT'")
    )

    __table_args__ = (
        UniqueConstraint("user_id", "date", name="uq_shift_assignment"),
        Index("idx_shift_assignments_shop_date", "shop_id", "date"),
    )


class AttendanceEvent(Base):
    __tablename__ = "attendance_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    date: Mapped[_date] = mapped_column("date", Date, nullable=False)
    type: Mapped[str] = mapped_column("type", Unicode(30), nullable=False)
    absence_reason: Mapped[str | None] = mapped_column(Unicode(40), nullable=True)
    start_time: Mapped[_time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[_time | None] = mapped_column(Time, nullable=True)
    minutes_delta: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    approved_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    is_void: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    voided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    voided_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )

    __table_args__ = (
        Index("idx_attendance_events_shop_date", "shop_id", "date"),
        Index("idx_attendance_events_user_date", "user_id", "date"),
    )


class ShiftSwapRequest(Base):
    __tablename__ = "shift_swap_requests"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=False
    )
    from_assignment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("shift_assignments.id", ondelete="NO ACTION"),
        nullable=False,
    )
    to_assignment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("shift_assignments.id", ondelete="NO ACTION"),
        nullable=False,
    )
    requested_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    approved_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'PENDING'")
    )
    reason: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        Index("idx_shift_swap_requests_shop_status", "shop_id", "status"),
        Index("idx_shift_swap_requests_assignments", "from_assignment_id", "to_assignment_id"),
    )
