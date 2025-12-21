from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import BaseModel


class UserAnswer(BaseModel):
    """Ответ пользователя на экран-вопрос."""

    __tablename__ = "user_answers"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    screen_id: Mapped[int] = mapped_column(
        ForeignKey("screens.id", ondelete="CASCADE"), index=True, nullable=False
    )

    answer_key: Mapped[str] = mapped_column(String(64), nullable=False)
    answer_text: Mapped[str | None] = mapped_column(Text)
    answer_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("files.id", ondelete="SET NULL"), index=True
    )
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )
    product_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("product_questions.id", ondelete="SET NULL"), index=True
    )

    user = relationship("User")
    screen = relationship("Screen")
    answer_file = relationship("File")
    product = relationship("Product")
    product_question = relationship("ProductQuestion")
