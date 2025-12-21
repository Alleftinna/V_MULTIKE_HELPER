from fastapi import Header, HTTPException, status, Cookie, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from passlib.context import CryptContext

from src.core.config import settings
from src.core.database import get_session
from src.models.admin_users import AdminUser

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return pwd_context.verify(password, password_hash)
    except Exception:
        return False


async def admin_required(
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_admin_token: str | None = Header(default=None, alias="X-Admin-Token"),
    admin_token_cookie: str | None = Cookie(default=None, alias="X-Admin-Token"),
    admin_session: str | None = Cookie(default=None, alias="admin_session"),
    session: AsyncSession = Depends(get_session),
):
    """Админ-аутентификация.

    Поддерживает:
    - Authorization: Bearer <token>
    - X-Admin-Token: <token>
    - Cookie: X-Admin-Token=<token>
    - Cookie: admin_session=<username> (для упрощённой сессии админа)
    """
    # 1) Username-based session
    if admin_session:
        q = select(AdminUser).where(
            AdminUser.username == admin_session, AdminUser.is_active == True
        )  # noqa: E712
        user = (await session.execute(q)).scalar_one_or_none()
        if user:
            return True

    # 2) Legacy token-based admin
    configured = (settings.ADMIN_API_TOKEN or "").strip()
    provided: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        provided = authorization.split(" ", 1)[1].strip()
    elif x_admin_token:
        provided = x_admin_token.strip()
    elif admin_token_cookie:
        provided = admin_token_cookie.strip()

    if configured and provided == configured:
        return True

    # Redirect unauthorized to login page
    raise HTTPException(status_code=302, headers={"Location": "/admin/login"})
