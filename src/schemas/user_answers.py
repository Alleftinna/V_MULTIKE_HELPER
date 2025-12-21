from pydantic import BaseModel, Field


class UserAnswerCreate(BaseModel):
    user_id: int
    screen_id: int
    answer_key: str
    answer_text: str | None = None
    answer_file_id: int | None = None
    product_id: int | None = None
    product_question_id: int | None = None


class UserAnswerUpdate(BaseModel):
    answer_text: str | None = None
    answer_file_id: int | None = None


class UserAnswerOut(BaseModel):
    id: int
    user_id: int
    screen_id: int
    answer_key: str
    answer_text: str | None
    answer_file_id: int | None

    class Config:
        from_attributes = True
