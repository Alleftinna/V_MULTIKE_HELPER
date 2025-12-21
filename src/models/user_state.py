from sqlalchemy import ForeignKey, Integer, String, Text, BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import BaseModel


class UserState(BaseModel):
    """Состояние пользователя в Telegram-боте."""

    __tablename__ = "user_states"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    chat_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    current_screen_id: Mapped[int | None] = mapped_column(
        ForeignKey("screens.id", ondelete="SET NULL"), index=True
    )

    selected_product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )
    promocode_id: Mapped[int | None] = mapped_column(
        ForeignKey("promocodes.id", ondelete="SET NULL"), index=True
    )

    # JSON-строка с массивом айди экранов (стек для кнопки Назад)
    screen_stack_json: Mapped[str | None] = mapped_column(Text)

    # Ожидаем ответ пользователя на вопрос
    waiting_answer_key: Mapped[str | None] = mapped_column(String(64))

    # Текущий индекс вопросов продукта в процессе оформления (если выбран продукт)
    current_question_index: Mapped[int | None] = mapped_column(Integer)
    # JSON map answer_key -> answer_text (для локального редактируемого состояния до оформления заказа)
    draft_answers_json: Mapped[str | None] = mapped_column(Text)

    # Последнее сообщение бота, которое мы редактируем для "бесшовных" переходов
    last_message_id: Mapped[int | None] = mapped_column(Integer)

    # Email, который пользователь ввел для поиска заказа
    search_email: Mapped[str | None] = mapped_column(String(255))

    user = relationship("User")
    current_screen = relationship("Screen", foreign_keys=[current_screen_id])
    selected_product = relationship("Product", foreign_keys=[selected_product_id])
    promocode = relationship("PromoCode", foreign_keys=[promocode_id])
