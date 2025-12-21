import aiomysql
from typing import Any, Dict, List, Optional

from src.core.config import settings
from src.core.logger import logger
from src.core.database import AsyncSessionLocal
from src.services.mysql_secrets import MySQLSecretsService
from src.core.crypto import decrypt_text


class MySQLClient:
    """Клиент для работы с внешней MySQL базой данных."""

    def __init__(self):
        self._pool: Optional[aiomysql.Pool] = None
        self._use_secrets: bool = False

    async def _get_pool(self) -> aiomysql.Pool:
        """Получить или создать пул подключений к MySQL."""
        if self._pool is None:
            # Попробуем использовать настройки из secrets, если они есть
            try:
                async with AsyncSessionLocal() as session:
                    secret = await MySQLSecretsService.get_active(session)
                    password = decrypt_text(secret.password_encrypted) if secret.password_encrypted else ""
                    self._use_secrets = True
                    self._pool = await aiomysql.create_pool(
                        host=secret.host,
                        port=secret.port,
                        user=secret.username,
                        password=password,
                        db=secret.database,
                        minsize=settings.MYSQL_POOL_MIN,
                        maxsize=settings.MYSQL_POOL_MAX,
                        autocommit=True,
                    )
                    logger.info(f"MySQL pool created using secret: {secret.name}")
            except Exception:
                # Fallback to settings
                logger.info("Using MySQL settings from config")
                self._pool = await aiomysql.create_pool(
                    host=settings.MYSQL_HOST,
                    port=settings.MYSQL_PORT,
                    user=settings.MYSQL_USER,
                    password=settings.MYSQL_PASSWORD,
                    db=settings.MYSQL_DB,
                    minsize=settings.MYSQL_POOL_MIN,
                    maxsize=settings.MYSQL_POOL_MAX,
                    autocommit=True,
                )
        return self._pool

    async def fetch_one(self, sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
        """Выполнить запрос и вернуть одну строку."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                await cursor.execute(sql, params)
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def fetch_all(self, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
        """Выполнить запрос и вернуть все строки."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor(aiomysql.DictCursor) as cursor:
                await cursor.execute(sql, params)
                rows = await cursor.fetchall()
                return [dict(row) for row in rows] if rows else []

    async def execute(self, sql: str, params: tuple = ()) -> int:
        """Выполнить запрос (INSERT, UPDATE, DELETE) и вернуть количество затронутых строк."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cursor:
                affected = await cursor.execute(sql, params)
                return affected

    async def insert_and_get_id(self, sql: str, params: tuple = ()) -> Optional[int]:
        """Выполнить INSERT и вернуть ID вставленной строки."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute(sql, params)
                return cursor.lastrowid

    async def close(self):
        """Закрыть пул подключений."""
        if self._pool:
            self._pool.close()
            await self._pool.wait_closed()
            self._pool = None


mysql_client = MySQLClient()

