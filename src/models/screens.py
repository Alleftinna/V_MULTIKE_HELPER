from sqlalchemy import Enum as SAEnum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.enums.enums import ScreenType
from src.models.base import BaseModel


class Screen(BaseModel):
    """Экран бота: содержит текст, медиа и кнопки."""

    __tablename__ = "screens"

    internal_name: Mapped[str] = mapped_column(String(255), unique=False, index=True)
    # Категория экрана (для группировки и навигации)
    category: Mapped[str | None] = mapped_column(String(255), index=True)
    title: Mapped[str | None] = mapped_column(String(255))
    text: Mapped[str | None] = mapped_column(Text)
    screen_type: Mapped[ScreenType] = mapped_column(
        SAEnum(ScreenType, name="screen_type"), nullable=False, index=True
    )

    media_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("files.id", ondelete="SET NULL"), index=True
    )

    media_file = relationship("File")

    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )

    product = relationship("Product")

    buttons = relationship(
        "Button",
        back_populates="screen",
        cascade="all, delete-orphan",
        foreign_keys="Button.screen_id",
        primaryjoin="Screen.id == Button.screen_id",
        order_by="Button.order_index",
    )

    # Для экранов-вопросов можно хранить ключ поля ответа (например, "age", "gender")
    answer_key: Mapped[str | None] = mapped_column(String(64))
