from sqlalchemy import Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy import Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.enums.enums import ButtonActionType
from src.models.base import BaseModel


class Button(BaseModel):
    """Кнопка, принадлежащая экрану и ведущая на другой экран или действие."""

    __tablename__ = "buttons"

    screen_id: Mapped[int] = mapped_column(
        ForeignKey("screens.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    text: Mapped[str] = mapped_column(String(255), nullable=False)
    action_type: Mapped[ButtonActionType] = mapped_column(
        SAEnum(ButtonActionType, name="button_action_type"), nullable=False
    )

    # Target action data
    target_screen_id: Mapped[int | None] = mapped_column(
        ForeignKey("screens.id", ondelete="SET NULL"), index=True
    )
    target_product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )
    target_url: Mapped[str | None] = mapped_column(Text)

    # If true, promocode visibility applies; otherwise button is shown regardless of promocodes
    is_category: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    screen = relationship("Screen", back_populates="buttons", foreign_keys=[screen_id])
    target_screen = relationship("Screen", foreign_keys=[target_screen_id])
    target_product = relationship("Product")
    promocodes = relationship(
        "PromoCodeButton", back_populates="button", cascade="all, delete-orphan"
    )
