from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Boolean,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import BaseModel


class PromoCode(BaseModel):
    """Промокод с ограничениями по времени и количеству использований."""

    __tablename__ = "promocodes"

    code: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    date_from: Mapped[datetime | None] = mapped_column(DateTime)
    date_to: Mapped[datetime | None] = mapped_column(DateTime)
    total_usage_limit: Mapped[int | None] = mapped_column(Integer)
    usage_per_user_limit: Mapped[int | None] = mapped_column(Integer)
    applies_to_all: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    buttons = relationship(
        "PromoCodeButton",
        back_populates="promocode",
        cascade="all, delete-orphan",
    )
    products = relationship(
        "PromoCodeProduct",
        back_populates="promocode",
        cascade="all, delete-orphan",
    )
    user_usages = relationship(
        "PromoCodeUserUsage",
        back_populates="promocode",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "date_from IS NULL OR date_to IS NULL OR date_from <= date_to",
            name="promocode_date_range_valid",
        ),
    )


class PromoCodeButton(BaseModel):
    """Привязка промокода к кнопке, на которую он распространяется."""

    __tablename__ = "promocode_buttons"

    promocode_id: Mapped[int] = mapped_column(
        ForeignKey("promocodes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    button_id: Mapped[int] = mapped_column(
        ForeignKey("buttons.id", ondelete="CASCADE"), index=True, nullable=False
    )

    promocode = relationship("PromoCode", back_populates="buttons")
    button = relationship("Button", back_populates="promocodes")


class PromoCodeProduct(BaseModel):
    """Привязка промокода к товару, на который он распространяется."""

    __tablename__ = "promocode_products"

    promocode_id: Mapped[int] = mapped_column(
        ForeignKey("promocodes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True, nullable=False
    )

    promocode = relationship("PromoCode", back_populates="products")
    # optional backref from Product not required for current logic


class PromoCodeUserUsage(BaseModel):
    """Использования промокода конкретным пользователем."""

    __tablename__ = "promocode_user_usage"

    promocode_id: Mapped[int] = mapped_column(
        ForeignKey("promocodes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    usage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    promocode = relationship("PromoCode", back_populates="user_usages")
    user = relationship("User", back_populates="promocode_usages")

    __table_args__ = (
        UniqueConstraint("promocode_id", "user_id", name="uq_promocode_user"),
    )
