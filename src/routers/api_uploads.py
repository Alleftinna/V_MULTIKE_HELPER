from base64 import b64decode
import io
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy import select
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_session
from src.services.files import FileService
from src.services.orders import OrderService
from src.core.config import settings
from src.integrations.telegram_client import tg_client
from src.models.user_state import UserState
from src.tasks.external_orders import task_create_external_order
from src.integrations.cloudpayments_client import CloudPaymentsClient
from src.enums.enums import PaymentMethod
from src.models.products import Product
from src.core.logger import logger

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


class CropResultIn(BaseModel):
    cropped_image_data_url: str = Field(..., description="data:image/jpeg;base64,...")
    product_id: int | None = None
    order_id: int | None = None
    user_id: int | None = None


@router.post("/crop-result")
async def upload_crop_result(
    payload: CropResultIn,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
):
    # Expect data URL format
    data_url = payload.cropped_image_data_url or ""
    if not data_url.startswith("data:") or ";base64," not in data_url:
        raise HTTPException(status_code=400, detail="Invalid data URL")
    header, b64data = data_url.split(",", 1)
    mime = header.split(":", 1)[1].split(";")[0] if ":" in header else "image/jpeg"
    try:
        raw = b64decode(b64data)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 data")

    # Wrap as UploadFile-like object using io.BytesIO
    class _InMemoryFile:
        def __init__(self, content: bytes, filename: str, content_type: str):
            self.file = io.BytesIO(content)
            self.filename = filename
            self.content_type = content_type
            self.size = len(content)

    upload_like = _InMemoryFile(raw, filename="crop.jpg", content_type=mime)

    # Decide bucket: user bucket for user uploads
    user_bucket = settings.S3_BUCKET_NAME_USER

    # Store to S3 via FileService
    new_file = await FileService.upload_and_create(
        session,
        file_obj=upload_like,
        mime_type=mime,
        public=True,
        bucket_name=user_bucket,
        created_by_user_id=payload.user_id,
    )

    # Link cropped image to order if provided
    order = None
    if payload.order_id:
        order = await OrderService.get(session, payload.order_id)
        order.cropped_image_file_id = new_file.id
        await session.flush()
        await session.commit()
        logger.info(f"Order {order.id} cropped image file_id set to {new_file.id}")

        # Определяем платный ли флоу: нет промокода и цена товара > 0
        prod = (
            await session.get(Product, order.product_id) if order.product_id else None
        )
        price_amount = float(getattr(prod, "price_amount", 0) or 0)
        is_paid_flow = (order.promocode_id is None) and (price_amount > 0)

        if is_paid_flow:
            try:
                cp = CloudPaymentsClient()
                pay_url = cp.generate_one_step_payment_link(
                    amount=price_amount,
                    currency="RUB",
                    product_name=(getattr(prod, "name", None) or "Товар"),
                    invoice_id=str(order.id),
                    account_id=str(order.user_id),
                    email=None,
                )
                # Notify user with payment link
                user_id_for_state = payload.user_id or order.user_id
                state = (
                    (
                        await session.execute(
                            select(UserState)
                            .where(UserState.user_id == user_id_for_state)
                            .order_by(UserState.updated_at.desc())
                        )
                    )
                    .scalars()
                    .first()
                )
                if state and pay_url:
                    prod_name = getattr(prod, "name", "") or "Товар"
                    prod_desc = getattr(prod, "description", None) or ""
                    price_str = f"{price_amount:.2f} RUB"
                    text = f"<b>{prod_name}</b>\n{prod_desc}\n\nСтоимость: {price_str}\n\nОплатите заказ по ссылке:"
                    reply_markup = {
                        "inline_keyboard": [
                            [
                                {"text": "💳 Оплатить", "url": pay_url},
                                {"text": "⬅ Назад", "callback_data": "back"},
                            ]
                        ]
                    }
                    await tg_client.send_message(
                        state.chat_id, text, reply_markup=reply_markup
                    )
                else:
                    logger.warning(
                        "Payment link not sent: state or pay_url missing",
                        extra={
                            "order_id": order.id,
                            "has_state": bool(state),
                            "has_url": bool(pay_url),
                        },
                    )
            except Exception:
                logger.exception(
                    "Failed to send payment link after crop upload",
                    extra={"order_id": order.id},
                )
        else:
            # Бесплатные/промокоды: как раньше — создаём внешний заказ
            
            background_tasks.add_task(task_create_external_order, order.id)

    # # Notify user in Telegram that the order is in processing
    # try:
    #     if payload.user_id:
    #         state = (
    #             await session.execute(
    #                 select(UserState)
    #                 .where(UserState.user_id == payload.user_id)
    #                 .order_by(UserState.updated_at.desc())
    #             )
    #         ).scalars().first()
    #         if state:
    #             await tg_client.send_message(
    #                 state.chat_id,
    #                 "Ваш заказ принят в обработку. Мы отправим видео, как только оно будет готово.",
    #             )
    # except Exception:
    #     # Silent failure; uploading should not fail due to notification issues
    #     pass

    return {"file_id": new_file.id, "url": new_file.url}
