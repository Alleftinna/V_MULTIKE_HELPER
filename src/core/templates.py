import os

from starlette.templating import Jinja2Templates
from src.core.config import settings

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join("templates/")

# Указываем путь к шаблонам
templates = Jinja2Templates(directory=TEMPLATES_DIR)


def _build_file_url(bucket: str | None, key: str | None) -> str | None:
    if not bucket or not key:
        return None
    base = (settings.S3_ENDPOINT_URL or "").rstrip("/")
    # Yandex Object Storage path-style URL
    return f"{base}/{bucket}/{key}"


def file_url(file_obj) -> str | None:
    try:
        # Prefer explicit URL if stored
        direct_url = getattr(file_obj, "url", None)
        if direct_url:
            return direct_url
        bucket = getattr(file_obj, "bucket", None)
        key = getattr(file_obj, "object_key", None)
        return _build_file_url(bucket, key)
    except Exception:
        return None


def thumb_url(file_obj) -> str | None:
    """
    Build thumbnail URL based on naming convention: original_key + "-thumb.jpg".
    Used for images where we generate thumbnails during upload. Falls back to direct URL if not image.
    """
    try:
        file_type = getattr(file_obj, "file_type", None)
        # Only images get thumbnails
        if not file_type or getattr(file_type, "value", None) != "image":
            return None
        bucket = getattr(file_obj, "bucket", None)
        key = getattr(file_obj, "object_key", None)
        if not bucket or not key:
            return None
        thumb_key = f"{key}-thumb.jpg"
        return _build_file_url(bucket, thumb_key)
    except Exception:
        return None


def _ext_from_url(url: str | None) -> str:
    if not url:
        return ""
    lower = url.lower()
    if "?" in lower:
        lower = lower.split("?", 1)[0]
    if "#" in lower:
        lower = lower.split("#", 1)[0]
    return lower.rsplit(".", 1)[-1] if "." in lower else ""


def is_image(file_obj) -> bool:
    try:
        ft = getattr(file_obj, "file_type", None)
        if getattr(ft, "value", None) == "image":
            return True
        mime = (getattr(file_obj, "mime_type", None) or "").lower()
        if mime.startswith("image/"):
            return True
        url = file_url(file_obj) or ""
        ext = _ext_from_url(url)
        return ext in {"jpg", "jpeg", "png", "gif", "webp", "bmp"}
    except Exception:
        return False


def is_video(file_obj) -> bool:
    try:
        ft = getattr(file_obj, "file_type", None)
        if getattr(ft, "value", None) == "video":
            return True
        mime = (getattr(file_obj, "mime_type", None) or "").lower()
        if mime.startswith("video/"):
            return True
        url = file_url(file_obj) or ""
        ext = _ext_from_url(url)
        return ext in {"mp4", "webm", "mov", "mkv", "avi"}
    except Exception:
        return False


def is_audio(file_obj) -> bool:
    try:
        ft = getattr(file_obj, "file_type", None)
        if getattr(ft, "value", None) == "audio":
            return True
        mime = (getattr(file_obj, "mime_type", None) or "").lower()
        if mime.startswith("audio/"):
            return True
        url = file_url(file_obj) or ""
        ext = _ext_from_url(url)
        return ext in {"mp3", "wav", "ogg", "m4a", "flac"}
    except Exception:
        return False


# expose helper to Jinja
templates.env.globals["file_url"] = file_url
templates.env.globals["thumb_url"] = thumb_url
templates.env.globals["is_image"] = is_image
templates.env.globals["is_video"] = is_video
templates.env.globals["is_audio"] = is_audio
