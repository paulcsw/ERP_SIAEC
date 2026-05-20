"""§5.3.1 shops"""
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Unicode,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base


class Shop(Base):
    __tablename__ = "shops"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(Unicode(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Unicode(200), nullable=False)
    parent_shop_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("shops.id", ondelete="NO ACTION"), nullable=True
    )
    is_lobby_visible: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    shop_level: Mapped[str] = mapped_column(
        Unicode(20), nullable=False, server_default=text("'WORKSHOP'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("(GETUTCDATE())")
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="NO ACTION"), nullable=True
    )

    parent = relationship("Shop", remote_side=[id], back_populates="children")
    children = relationship("Shop", back_populates="parent")

    __table_args__ = (
        CheckConstraint(
            "shop_level IN ('PARENT','WORKSHOP')",
            name="ck_shops_shop_level",
        ),
        Index("idx_shops_parent", "parent_shop_id"),
        Index("idx_shops_lobby_visible", "is_lobby_visible"),
    )
