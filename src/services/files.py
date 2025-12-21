from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.filters import apply_enum_filter
from src.enums.enums import FileType
from src.errors import ConflictError, NotFoundError
from src.models.files import File
from fastapi import UploadFile
from PIL import Image
import io

from src.integrations.s3 import s3_service
from src.core.config import settings
from src.schemas.files import FileCreate, FileUpdate


class FileService:
    @staticmethod
    async def list(
        session: AsyncSession,
        *,
        q: str | None,
        file_type: FileType | None,
        bucket: str | None = None,
        offset: int,
        limit: int,
    ):
        base: Select = select(File)
        if bucket:
            base = base.where(File.bucket == bucket)
        if q:
            qs = q.strip()
            base = base.where(File.original_filename.ilike(f"%{qs}%"))
        base = apply_enum_filter(base, File.file_type, file_type)
        total = (
            await session.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()
        items = (
            (
                await session.execute(
                    base.order_by(File.created_at.desc()).offset(offset).limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return total, items

    @staticmethod
    async def get(session: AsyncSession, file_id: int) -> File:
        file = await session.get(File, file_id)
        if not file:
            raise NotFoundError("File not found")
        return file

    @staticmethod
    async def create(session: AsyncSession, payload: FileCreate) -> File:
        exists = (
            await session.execute(
                select(File).where(
                    (File.bucket == payload.bucket_name)
                    & (File.object_key == payload.storage_key)
                )
            )
        ).scalar_one_or_none()
        if exists:
            raise ConflictError("File already exists in bucket with the same key")
        file = File(
            original_filename=payload.original_filename,
            storage_provider="s3",
            bucket=payload.bucket_name,
            object_key=payload.storage_key,
            file_type=payload.file_type,
            mime_type=payload.mime_type,
            size_bytes=payload.size,
        )
        session.add(file)
        await session.flush()
        await session.commit()
        await session.refresh(file)
        return file

    @staticmethod
    async def upload_and_create(
        session: AsyncSession,
        *,
        file_obj: UploadFile,
        mime_type: str | None = None,
        bucket_name: str | None = None,
        public: bool = True,
        created_by_user_id: int | None = None,
    ) -> File:
        bucket = bucket_name or s3_service.bucket_name
        key = s3_service.upload_file(
            file_obj,
            content_type=mime_type,
            acl=("public-read" if public else "private"),
            bucket=bucket,
        )
        detected_mime = (
            mime_type
            or getattr(file_obj, "content_type", None)
            or "application/octet-stream"
        )
        # Infer file type from mime
        if detected_mime.startswith("image/"):
            ftype = FileType.IMAGE
        elif detected_mime.startswith("video/"):
            ftype = FileType.VIDEO
        elif detected_mime.startswith("audio/"):
            ftype = FileType.AUDIO
        elif detected_mime in ("application/pdf",):
            ftype = FileType.DOCUMENT
        else:
            ftype = FileType.OTHER

        # Build public URL
        base = (settings.S3_ENDPOINT_URL or "").rstrip("/")
        url = f"{base}/{bucket}/{key}"

        new_file = File(
            original_filename=(file_obj.filename or key),
            storage_provider="s3",
            bucket=bucket,
            object_key=key,
            url=url,
            file_type=ftype,
            mime_type=detected_mime,
            size_bytes=getattr(file_obj, "size", 0) or 0,
            created_by_user_id=created_by_user_id,
        )
        session.add(new_file)
        await session.flush()
        # Generate thumbnail for images
        if ftype == FileType.IMAGE:
            try:
                file_obj.file.seek(0)
                image = Image.open(file_obj.file)
                image = image.convert("RGB")
                image.thumbnail((256, 256))
                buf = io.BytesIO()
                image.save(buf, format="JPEG", quality=80)
                thumb_key = f"{key}-thumb.jpg"
                s3_service.upload_bytes(
                    buf.getvalue(),
                    thumb_key,
                    content_type="image/jpeg",
                    acl=("public-read" if public else "private"),
                    bucket=bucket,
                )
            except Exception:
                pass
        await session.commit()
        await session.refresh(new_file)
        return new_file

    @staticmethod
    async def update(session: AsyncSession, file_id: int, payload: FileUpdate) -> File:
        file = await session.get(File, file_id)
        if not file:
            raise NotFoundError("File not found")
        for k, v in payload.model_dump(exclude_unset=True).items():
            setattr(file, k, v)
        await session.flush()
        await session.commit()
        await session.refresh(file)
        return file

    @staticmethod
    async def delete(session: AsyncSession, file_id: int) -> None:
        file = await session.get(File, file_id)
        if not file:
            raise NotFoundError("File not found")
        # delete from S3 first
        if file.object_key and file.bucket:
            try:
                s3_service.delete_file(file.object_key, bucket=file.bucket)
            except Exception:
                pass
        await session.delete(file)
        await session.commit()
        return None

    @staticmethod
    async def generate_image_thumbnail(file: File, public: bool = True) -> None:
        """
        Generate and upload a 256px JPEG thumbnail for the provided image File.
        Safe to call multiple times; it overwrites the thumbnail key.
        """
        try:
            if file.file_type != FileType.IMAGE:
                return
            if not file.object_key:
                return
            # Download original
            buf, content_type = s3_service.download_file(
                file.object_key, bucket=file.bucket
            )
            buf.seek(0)
            image = Image.open(buf)
            image = image.convert("RGB")
            image.thumbnail((256, 256))
            out = io.BytesIO()
            image.save(out, format="JPEG", quality=80)
            thumb_key = f"{file.object_key}-thumb.jpg"
            s3_service.upload_bytes(
                out.getvalue(),
                thumb_key,
                content_type="image/jpeg",
                acl=("public-read" if public else "private"),
                bucket=file.bucket,
            )
        except Exception:
            # Do not raise in batch
            pass
