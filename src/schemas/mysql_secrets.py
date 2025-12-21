from pydantic import BaseModel, Field


class MySQLSecretCreate(BaseModel):
    name: str = Field(..., max_length=100)
    host: str = Field(..., max_length=255)
    port: int = Field(3306, ge=1, le=65535)
    database: str = Field(..., max_length=255)
    username: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1)
    is_active: bool = True


class MySQLSecretUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    host: str | None = Field(default=None, max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)
    database: str | None = Field(default=None, max_length=255)
    username: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=0)
    is_active: bool | None = None


class MySQLSecretOut(BaseModel):
    id: int
    name: str
    host: str
    port: int
    database: str
    username_masked: str
    is_active: bool

    class Config:
        from_attributes = True


