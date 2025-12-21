from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.filters import apply_bool_filter
from src.errors import ConflictError, NotFoundError
from src.models.users import User
from src.schemas.users import UserCreate, UserUpdate


class UserService:
    @staticmethod
    async def list(
        session: AsyncSession,
        *,
        q: str | None,
        is_active: bool | None,
        offset: int,
        limit: int,
    ):
        base: Select = select(User)
        if q:
            qs = q.strip()
            base = base.where((User.tg_username.ilike(f"%{qs}%")))
        base = apply_bool_filter(base, User.is_active, is_active)
        total = (
            await session.execute(select(func.count()).select_from(base.subquery()))
        ).scalar_one()
        items = (
            (
                await session.execute(
                    base.order_by(User.created_at.desc()).offset(offset).limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return total, items

    @staticmethod
    async def get(session: AsyncSession, user_id: int) -> User:
        user = await session.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")
        return user

    @staticmethod
    async def create(session: AsyncSession, payload: UserCreate) -> User:
        exists = (
            await session.execute(
                select(User).where(User.tg_user_id == payload.tg_user_id)
            )
        ).scalar_one_or_none()
        if exists:
            raise ConflictError("User with tg_user_id already exists")
        user = User(**payload.model_dump(exclude_unset=True))
        session.add(user)
        await session.flush()
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    async def update(session: AsyncSession, user_id: int, payload: UserUpdate) -> User:
        user = await session.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")
        for k, v in payload.model_dump(exclude_unset=True).items():
            setattr(user, k, v)
        await session.flush()
        await session.commit()
        await session.refresh(user)
        return user

    @staticmethod
    async def delete(session: AsyncSession, user_id: int) -> None:
        user = await session.get(User, user_id)
        if not user:
            raise NotFoundError("User not found")
        await session.delete(user)
        await session.commit()
        return None
