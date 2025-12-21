from sqlalchemy import (
    Boolean,
    Integer,
    Enum as SAEnum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.enums.enums import Currency
from src.models.base import BaseModel


class Product(BaseModel):
    """Товар (ролик) для заказа."""

    __tablename__ = "products"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)

    preview_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("files.id", ondelete="SET NULL"), index=True
    )
    video_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("files.id", ondelete="SET NULL"), index=True
    )

    aspect_ratio: Mapped[str | None] = mapped_column(
        String(16)
    )  # например "9:16", "1:1"

    external_id: Mapped[str | None] = mapped_column(String(255), unique=False)
    gender: Mapped[int] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    price_amount: Mapped[float] = mapped_column(
        Numeric(10, 2), default=0, nullable=False
    )
    currency: Mapped[Currency] = mapped_column(
        SAEnum(Currency, name="currency"), default=Currency.RUB, nullable=False
    )

    age: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    preview_file = relationship("File", foreign_keys=[preview_file_id])
    video_file = relationship("File", foreign_keys=[video_file_id])

    orders = relationship("Order", back_populates="product")
    questions = relationship(
        "ProductQuestion", back_populates="product", cascade="all, delete-orphan"
    )
