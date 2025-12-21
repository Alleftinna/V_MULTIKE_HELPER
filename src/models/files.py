from sqlalchemy import (
    BigInteger,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.enums.enums import FileType
from src.models.base import BaseModel


class File(BaseModel):
    """Файл, хранящийся во внешнем хранилище (например, S3)."""

    __tablename__ = "files"

    file_type: Mapped[FileType] = mapped_column(
        SAEnum(FileType, name="file_type"), nullable=False, index=True
    )
    storage_provider: Mapped[str] = mapped_column(
        String(50), default="s3", nullable=False
    )
    bucket: Mapped[str] = mapped_column(String(255), nullable=False)
    object_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    url: Mapped[str | None] = mapped_column(String(2048))
    original_filename: Mapped[str | None] = mapped_column(String(255))
    mime_type: Mapped[str | None] = mapped_column(String(100))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    etag: Mapped[str | None] = mapped_column(String(128))
    checksum_md5: Mapped[str | None] = mapped_column(String(64))

    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_by_user = relationship(
        "User",
        back_populates="created_files",
        foreign_keys=[created_by_user_id],
    )

    __table_args__ = (
        UniqueConstraint("bucket", "object_key", name="uq_files_bucket_object_key"),
    )
