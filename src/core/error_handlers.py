from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.exceptions import HTTPException
from urllib.parse import urlencode, urlparse, parse_qsl, urlunparse

from src.errors.exceptions import AppError


def _build_safe_redirect(
    request: Request, *, fallback: str, message: str, status_code: int = 400
) -> RedirectResponse | JSONResponse:
    # Prefer Referer if it's different from the current URL and looks like admin page
    ref = request.headers.get("referer") or ""
    current = str(request.url)
    target = ref if (ref and not ref.startswith(current)) else fallback
    # If still equals current (or empty), use fallback
    if not target or target == current:
        target = fallback
    parts = urlparse(target)
    q = dict(parse_qsl(parts.query))
    # Break redirect loops: if we've already flashed once, return JSON instead
    if q.get("flash") == "1":
        return JSONResponse(status_code=status_code, content={"detail": message})
    # Do not duplicate the same error param
    if not q.get("error"):
        q["error"] = message
    q["flash"] = "1"
    new_query = urlencode(q)
    new_url = urlunparse(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            parts.params,
            new_query,
            parts.fragment,
        )
    )
    # If redirecting to the same current URL again, drop to fallback without error param loop
    if new_url == current:
        new_url = fallback if fallback else "/admin"
    return RedirectResponse(url=new_url, status_code=303)


async def app_error_handler(request: Request, exc: AppError):
    # For admin pages, redirect back with a flash-style error in query string on non-GET methods only
    if str(getattr(request.url, "path", "")).startswith("/admin"):
        if request.method and request.method.upper() != "GET":
            return _build_safe_redirect(
                request,
                fallback="/admin",
                message=exc.message,
                status_code=exc.status_code,
            )
        # Avoid redirect loops on GET: respond JSON so page doesn't keep redirecting
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.message}
        )
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


async def http_error_handler(request: Request, exc: HTTPException):
    # Turn admin HTTP errors into flash messages + redirect back (non-GET only)
    if str(getattr(request.url, "path", "")).startswith("/admin"):
        # Honor explicit redirects (e.g., to /admin/login)
        if exc.status_code in (301, 302, 303, 307, 308):
            headers = getattr(exc, "headers", {}) or {}
            location = (
                headers.get("location") or headers.get("Location") or "/admin/login"
            )
            return RedirectResponse(url=location, status_code=exc.status_code)
        detail = (
            exc.detail
            if isinstance(exc.detail, str)
            else (
                exc.detail.get("detail")
                if isinstance(exc.detail, dict)
                else str(exc.detail)
            )
        )
        if request.method and request.method.upper() != "GET":
            # For unauthorized, send to login page directly
            if exc.status_code in (401, 403):
                return _build_safe_redirect(
                    request,
                    fallback="/admin/login",
                    message=detail or f"HTTP {exc.status_code}",
                    status_code=exc.status_code,
                )
            # For others, fallback to /admin to avoid loops
            return _build_safe_redirect(
                request,
                fallback="/admin",
                message=detail or f"HTTP {exc.status_code}",
                status_code=exc.status_code,
            )
        # On GET, avoid redirect loops by returning JSON
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail or f"HTTP {exc.status_code}"},
        )
    # fallback to JSON
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
