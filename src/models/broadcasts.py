from sqlalchemy import Enum as SAEnum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.enums.enums import BroadcastDeliveryStatus
from src.models.base import BaseModel


class Broadcast(BaseModel):
    """Рассылка: текст + медиа + опциональная ссылка."""

    __tablename__ = "broadcasts"

    title: Mapped[str | None] = mapped_column(String(255))
    text: Mapped[str | None] = mapped_column(Text)

    media_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("files.id", ondelete="SET NULL"), index=True
    )

    link_url: Mapped[str | None] = mapped_column(String(2048))
    link_text: Mapped[str | None] = mapped_column(String(255))

    media_file = relationship("File")
    deliveries = relationship(
        "BroadcastDelivery", back_populates="broadcast", cascade="all, delete-orphan"
    )


class BroadcastDelivery(BaseModel):
    """Доставка рассылки конкретному пользователю."""

    __tablename__ = "broadcast_deliveries"

    broadcast_id: Mapped[int] = mapped_column(
        ForeignKey("broadcasts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    status: Mapped[BroadcastDeliveryStatus] = mapped_column(
        SAEnum(BroadcastDeliveryStatus, name="broadcast_delivery_status"),
        default=BroadcastDeliveryStatus.PENDING,
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text)

    broadcast = relationship("Broadcast", back_populates="deliveries")
    user = relationship("User", back_populates="broadcast_deliveries")
