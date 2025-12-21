from typing import Any
from cryptography.fernet import Fernet
from src.core.config import settings
from src.core.logger import logger

_fernet: Fernet | None = None


def get_fernet() -> Fernet:
    global _fernet
    if _fernet is not None:
        return _fernet
    key = getattr(settings, "SECRETS_KEY", "") or ""
    if not key:
        logger.error("SECRETS_KEY is not configured; cannot encrypt/decrypt secrets")
        raise RuntimeError("SECRETS_KEY is not configured")
    try:
        _fernet = Fernet(key.encode("utf-8"))
        return _fernet
    except Exception as e:
        logger.exception("Invalid SECRETS_KEY provided", extra={"error": str(e)})
        raise


def encrypt_text(plain: str) -> str:
    f = get_fernet()
    token = f.encrypt(plain.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_text(token: str | None) -> str | None:
    if not token:
        return None
    f = get_fernet()
    value = f.decrypt(token.encode("utf-8"))
    return value.decode("utf-8")


