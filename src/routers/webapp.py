from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from src.core.templates import templates
import base64, json

router = APIRouter(prefix="/webapp", tags=["webapp"])


@router.get("", response_class=HTMLResponse)
async def webapp_index(
    request: Request,
    product_id: int | None = None,
    ratio: str | None = None,
    q: str | None = None,
):
    meta = {}
    if q:
        try:
            meta = json.loads(
                base64.urlsafe_b64decode(q.encode("utf-8")).decode("utf-8")
            )
        except Exception:
            meta = {}
    payload = {
        "request": request,
        "product_id": product_id,
        "ratio": ratio or "",
        "meta": meta,
    }
    return templates.TemplateResponse("webapp.html", payload)
