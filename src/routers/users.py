from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_session
from src.core.pagination import Page, PageMeta, paginate_params
from src.core.security import admin_required
from src.schemas.users import UserCreate, UserOut, UserUpdate
from src.services.users import UserService


router = APIRouter(prefix="/users", tags=["users"])


@router.get("/", response_model=Page[UserOut])
async def list_users(
    q: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    current_page, current_size = paginate_params(page, page_size)
    offset = (current_page - 1) * current_size
    total, items = await UserService.list(
        session, q=q, is_active=is_active, offset=offset, limit=current_size
    )
    pages = (total + current_size - 1) // current_size if total else 0
    return Page[UserOut](
        items=items,
        meta=PageMeta(
            page=current_page, page_size=current_size, total=total, pages=pages
        ),
    )


@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: int, session: AsyncSession = Depends(get_session)):
    return await UserService.get(session, user_id)


@router.post(
    "/",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(admin_required)],
)
async def create_user(
    payload: UserCreate, session: AsyncSession = Depends(get_session)
):
    return await UserService.create(session, payload)


@router.patch(
    "/{user_id}", response_model=UserOut, dependencies=[Depends(admin_required)]
)
async def update_user(
    user_id: int, payload: UserUpdate, session: AsyncSession = Depends(get_session)
):
    return await UserService.update(session, user_id, payload)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(admin_required)],
)
async def delete_user(user_id: int, session: AsyncSession = Depends(get_session)):
    await UserService.delete(session, user_id)
    return None
