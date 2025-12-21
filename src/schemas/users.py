from datetime import datetime

from pydantic import BaseModel, Field

from src.enums.enums import UserRole


class UserCreate(BaseModel):
    tg_user_id: int
    tg_username: str | None = Field(default=None, max_length=255)
    role: UserRole = UserRole.USER
    is_active: bool = True
    language_code: str | None = Field(default=None, max_length=8)


class UserUpdate(BaseModel):
    tg_username: str | None = Field(default=None, max_length=255)
    role: UserRole | None = None
    is_active: bool | None = None
    language_code: str | None = Field(default=None, max_length=8)
    last_seen_at: datetime | None = None


class UserOut(BaseModel):
    id: int
    tg_user_id: int
    tg_username: str | None
    role: UserRole
    is_active: bool
    language_code: str | None
    last_seen_at: datetime | None

    class Config:
        from_attributes = True
