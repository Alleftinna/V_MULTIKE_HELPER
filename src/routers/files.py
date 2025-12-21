from fastapi import (
    APIRouter,
    Depends,
    File as UploadFileParam,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_session
from src.core.pagination import Page, PageMeta, paginate_params
from src.core.security import admin_required
from src.enums.enums import FileType
from src.schemas.files import FileCreate, FileOut, FileUpdate
from src.services.files import FileService
from src.core.config import settings


router = APIRouter(prefix="/files", tags=["files"])


@router.get("/", response_model=Page[FileOut])
async def list_files(
    q: str | None = Query(default=None),
    file_type: FileType | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    current_page, current_size = paginate_params(page, page_size)
    offset = (current_page - 1) * current_size
    total, items = await FileService.list(
        session, q=q, file_type=file_type, offset=offset, limit=current_size
    )
    pages = (total + current_size - 1) // current_size if total else 0
    return Page[FileOut](
        items=items,
        meta=PageMeta(
            page=current_page, page_size=current_size, total=total, pages=pages
        ),
    )


@router.get("/{file_id}", response_model=FileOut)
async def get_file(file_id: int, session: AsyncSession = Depends(get_session)):
    return await FileService.get(session, file_id)


@router.post(
    "/",
    response_model=FileOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(admin_required)],
)
async def create_file(
    payload: FileCreate, session: AsyncSession = Depends(get_session)
):
    return await FileService.create(session, payload)


@router.patch(
    "/{file_id}", response_model=FileOut, dependencies=[Depends(admin_required)]
)
async def update_file(
    file_id: int, payload: FileUpdate, session: AsyncSession = Depends(get_session)
):
    return await FileService.update(session, file_id, payload)


@router.delete(
    "/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(admin_required)],
)
async def delete_file(file_id: int, session: AsyncSession = Depends(get_session)):
    await FileService.delete(session, file_id)
    return None


@router.post(
    "/upload",
    response_model=FileOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(admin_required)],
)
async def upload_file(
    file: UploadFile = UploadFileParam(...),
    session: AsyncSession = Depends(get_session),
):
    admin_bucket = settings.S3_BUCKET_NAME_ADMIN or settings.S3_BUCKET_NAME
    return await FileService.upload_and_create(
        session, file_obj=file, bucket_name=admin_bucket
    )
