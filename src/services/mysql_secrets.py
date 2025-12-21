from typing import Sequence
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.crypto import encrypt_text
from src.errors import NotFoundError
from src.models.mysql_secrets import MySQLSecret
from src.schemas.mysql_secrets import MySQLSecretCreate, MySQLSecretUpdate


class MySQLSecretsService:
    @staticmethod
    async def get_active(session: AsyncSession) -> MySQLSecret:
        query = (
            select(MySQLSecret)
            .where(MySQLSecret.is_active.is_(True))
            .order_by(MySQLSecret.updated_at.desc())
        )
        item = (await session.execute(query)).scalars().first()
        if not item:
            raise NotFoundError("Active MySQL secret not found")
        return item

    @staticmethod
    async def list(
        session: AsyncSession,
        *,
        q: str | None,
        offset: int,
        limit: int,
    ) -> tuple[int, Sequence[MySQLSecret]]:
        base: Select = select(MySQLSecret)
        if q:
            qs = q.strip()
            base = base.where(
                (MySQLSecret.name.ilike(f"%{qs}%"))
                | (MySQLSecret.host.ilike(f"%{qs}%"))
                | (MySQLSecret.database.ilike(f"%{qs}%"))
            )
        total_q = select(func.count()).select_from(base.subquery())
        total = (await session.execute(total_q)).scalar_one()
        items_q = base.order_by(MySQLSecret.created_at.desc()).offset(offset).limit(limit)
        items = (await session.execute(items_q)).scalars().all()
        return total, items

    @staticmethod
    async def get(session: AsyncSession, secret_id: int) -> MySQLSecret:
        item = await session.get(MySQLSecret, secret_id)
        if not item:
            raise NotFoundError("MySQL secret not found")
        return item

    @staticmethod
    async def create(session: AsyncSession, payload: MySQLSecretCreate) -> MySQLSecret:
        password_encrypted = encrypt_text(payload.password)
        item = MySQLSecret(
            name=payload.name,
            host=payload.host,
            port=payload.port,
            database=payload.database,
            username=payload.username,
            password_encrypted=password_encrypted,
            is_active=payload.is_active,
        )
        session.add(item)
        await session.flush()
        await session.commit()
        await session.refresh(item)
        return item

    @staticmethod
    async def update(
        session: AsyncSession, secret_id: int, payload: MySQLSecretUpdate
    ) -> MySQLSecret:
        item = await session.get(MySQLSecret, secret_id)
        if not item:
            raise NotFoundError("MySQL secret not found")
        data = payload.model_dump(exclude_unset=True)
        # handle password separately
        new_password = data.pop("password", None)
        for k, v in data.items():
            setattr(item, k, v)
        if new_password is not None and new_password != "":
            item.password_encrypted = encrypt_text(new_password)
        await session.flush()
        await session.commit()
        await session.refresh(item)
        return item


