from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import BaseModel
from enum import Enum
from sqlalchemy import Enum as SAEnum


class AnswerKeys(Enum):
    DATE_BIRTH = "DATE_BIRTH"
    GENDER = "GENDER"
    NAME = "NAME"


class ProductQuestion(BaseModel):
    """Вопрос, относящийся к конкретному продукту."""

    __tablename__ = "product_questions"

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    answer_key: Mapped[AnswerKeys] = mapped_column(
        SAEnum(AnswerKeys, name="answer_keys"), nullable=False
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)

    product = relationship("Product", back_populates="questions")
