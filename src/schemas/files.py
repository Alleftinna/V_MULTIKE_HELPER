from pydantic import BaseModel, Field

from src.enums.enums import FileType


class FileCreate(BaseModel):
    original_filename: str = Field(min_length=1, max_length=255)
    storage_key: str = Field(min_length=1, max_length=512)
    bucket_name: str = Field(min_length=1, max_length=255)
    file_type: FileType
    mime_type: str = Field(min_length=1, max_length=100)
    size: int
    description: str | None = None


class FileUpdate(BaseModel):
    description: str | None = None


class FileOut(BaseModel):
    id: int
    original_filename: str
    storage_key: str
    bucket_name: str
    file_type: FileType
    mime_type: str
    size: int
    description: str | None

    class Config:
        from_attributes = True
