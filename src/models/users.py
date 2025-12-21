from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, String, BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.enums.enums import UserRole
from src.models.base import BaseModel


class User(BaseModel):
    """Пользователь Telegram."""

    __tablename__ = "users"

    tg_user_id: Mapped[int] = mapped_column(BigInteger, index=True, unique=True)
    tg_username: Mapped[str | None] = mapped_column(String(255), index=True)
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, name="user_role"), default=UserRole.USER, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    language_code: Mapped[str | None] = mapped_column(String(8))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)
    consent_accepted_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Relations
    orders = relationship("Order", back_populates="user")
    promocode_usages = relationship("PromoCodeUserUsage", back_populates="user")
    broadcast_deliveries = relationship("BroadcastDelivery", back_populates="user")
    created_files = relationship("File", back_populates="created_by_user")
