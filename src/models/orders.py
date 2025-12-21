from sqlalchemy import Enum as SAEnum, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.enums.enums import Currency, OrderStatus, PaymentMethod
from src.models.base import BaseModel


class Order(BaseModel):
    """Заказ на создание поздравительного видео."""

    __tablename__ = "orders"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )

    promocode_id: Mapped[int | None] = mapped_column(
        ForeignKey("promocodes.id", ondelete="SET NULL"), index=True
    )

    # Ссылка на готовый файл в бакете (через таблицу files)
    result_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("files.id", ondelete="SET NULL"), index=True
    )

    # Ссылка на обрезанное пользователем изображение (через таблицу files)
    cropped_image_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("files.id", ondelete="SET NULL"), index=True
    )

    payment_method: Mapped[PaymentMethod] = mapped_column(
        SAEnum(PaymentMethod, name="payment_method"),
        nullable=False,
        default=PaymentMethod.OTHER,
    )
    status: Mapped[OrderStatus] = mapped_column(
        SAEnum(OrderStatus, name="order_status"),
        nullable=False,
        default=OrderStatus.NEW,
    )
    amount: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    currency: Mapped[Currency] = mapped_column(
        SAEnum(Currency, name="currency"), default=Currency.RUB, nullable=False
    )

    # Напрямую сохраняем внешний референс платежа, если используем платежный провайдер
    payment_external_id: Mapped[str | None] = mapped_column(String(255))

    # ID заказа во внешней MySQL таблице
    external_order_id: Mapped[int | None] = mapped_column(index=True)

    user = relationship("User", back_populates="orders")
    product = relationship("Product", back_populates="orders")
    promocode = relationship("PromoCode")
    result_file = relationship("File", foreign_keys=[result_file_id])
    cropped_image_file = relationship("File", foreign_keys=[cropped_image_file_id])

    __table_args__ = (
        UniqueConstraint("payment_external_id", name="uq_orders_payment_external_id"),
    )
