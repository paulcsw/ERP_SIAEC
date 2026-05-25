"""ERP v2 RFO movement and period/authentication schema extensions."""
from datetime import date as _date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    Unicode,
    UnicodeText,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base


class RfoShopVisit(Base):
    __tablename__ = "rfo_shop_visits"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    work_package_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("work_packages.id", ondelete="NO ACTION"),
        nullable=False,
    )
    shop_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=False
    )
    from_shop_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=True
    )
    owner_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    accepted_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'ACTIVE'")
    )
    note: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )

    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])
    shop = relationship("Shop", foreign_keys=[shop_id])
    from_shop = relationship("Shop", foreign_keys=[from_shop_id])

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE','COMPLETED','CANCELLED')",
            name="ck_rfo_shop_visits_status",
        ),
        Index("idx_rfo_shop_visits_wp", "work_package_id"),
        Index("idx_rfo_shop_visits_shop_status", "shop_id", "status"),
        Index("idx_rfo_shop_visits_owner", "owner_user_id"),
    )


class RfoTransferRequest(Base):
    __tablename__ = "rfo_transfer_requests"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    work_package_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("work_packages.id", ondelete="NO ACTION"),
        nullable=False,
    )
    source_visit_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("rfo_shop_visits.id", ondelete="NO ACTION"),
        nullable=True,
    )
    from_shop_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=False
    )
    to_shop_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=False
    )
    requested_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    work_done_summary: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    receiver_note: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    status: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'PENDING'")
    )
    accepted_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rejected_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    rejected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )

    work_package = relationship("WorkPackage", foreign_keys=[work_package_id])
    source_visit = relationship("RfoShopVisit", foreign_keys=[source_visit_id])
    from_shop = relationship("Shop", foreign_keys=[from_shop_id])
    to_shop = relationship("Shop", foreign_keys=[to_shop_id])

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','ACCEPTED','REJECTED','CANCELLED')",
            name="ck_rfo_transfer_requests_status",
        ),
        Index("idx_rfo_transfer_requests_wp_status", "work_package_id", "status"),
        Index("idx_rfo_transfer_requests_to_shop_status", "to_shop_id", "status"),
        Index("idx_rfo_transfer_requests_from_shop", "from_shop_id"),
    )


class OperationalPeriod(Base):
    __tablename__ = "operational_periods"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    period_key: Mapped[str] = mapped_column(Unicode(7), nullable=False, unique=True)
    start_date: Mapped[_date] = mapped_column(Date, nullable=False)
    end_date: Mapped[_date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'OPEN'")
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    close_preview_json: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    locked_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('OPEN','CLOSING','LOCKED','ARCHIVED')",
            name="ck_operational_periods_status",
        ),
        CheckConstraint("end_date >= start_date", name="ck_operational_periods_dates"),
        Index("idx_operational_periods_status", "status"),
        Index("idx_operational_periods_current", "is_current"),
    )


class AuthIdentity(Base):
    __tablename__ = "auth_identities"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=False
    )
    provider: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'LOCAL'")
    )
    login_id: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Unicode(500), nullable=True)
    password_reset_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    failed_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )

    user = relationship("User", foreign_keys=[user_id])

    __table_args__ = (
        CheckConstraint(
            "provider IN ('LOCAL','AZURE')",
            name="ck_auth_identities_provider",
        ),
        CheckConstraint("failed_attempts >= 0", name="ck_auth_identities_attempts"),
        UniqueConstraint("provider", "login_id", name="uq_auth_provider_login"),
        UniqueConstraint("user_id", "provider", name="uq_auth_user_provider"),
        Index("idx_auth_identities_user", "user_id"),
    )
