from typing import Any
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import AsyncSessionLocal
from src.integrations.mysql import mysql_client
from src.models.orders import Order
from src.schemas.external_mysql import ProductDataInsert
from src.enums.enums import OrderStatus, FileType
from src.models.files import File
from src.integrations.telegram_client import tg_client
from sqlalchemy import select
from src.models.user_state import UserState
from src.core.logger import logger
from src.core.config import settings


async def _get_session() -> AsyncSession:
    return AsyncSessionLocal()


async def task_create_external_order(order_id: int) -> None:
    """Create an order record in external MySQL and store returned id into Order.external_order_id.

    Runs independently of the API request in background.
    """
    session: AsyncSession | None = None
    logger.info(f"Creating external order for order {order_id}")
    try:
        session = await _get_session()
        order = await session.get(Order, order_id)
        if not order:
            return
        if order.external_order_id:
            return
        # Prepare data from product and order (avoid lazy-load; fetch explicitly)
        product = None
        if order.product_id:
            try:
                from src.models.products import Product  # local import to avoid cycles

                product = await session.get(Product, order.product_id)
            except Exception:
                product = None
        male_val = (
            "1"
            if (getattr(product, "gender", None) == 1)
            else ("0" if getattr(product, "gender", None) == 2 else "")
        )
        # Derive photo URL from cropped image file if present
        photo_url = None
        try:
            if getattr(order, "cropped_image_file_id", None):
                f = await session.get(File, order.cropped_image_file_id)  # type: ignore[attr-defined]
                if f:
                    photo_url = getattr(f, "url", None)
                    if (
                        not photo_url
                        and getattr(f, "bucket", None)
                        and getattr(f, "object_key", None)
                    ):
                        base = (settings.S3_ENDPOINT_URL or "").rstrip("/")
                        photo_url = f"{base}/{f.bucket}/{f.object_key}"
        except Exception:
            photo_url = None

        data = ProductDataInsert(
            child_name=None,
            male=male_val,
            BirthData=None,
            type_hair="0",
            color_hair="0",
            status="111",
            num_series=(
                int(getattr(product, "external_id", 0))
                if getattr(product, "external_id", None)
                and str(getattr(product, "external_id")).isdigit()
                else 0
            ),
            phone=None,
            url_to_photo=photo_url,
            date=datetime.now(),
            age=str(getattr(product, "age", 0) or 0),
            finish_date=None,
            photo_id_avatar=None,
        )

        # Build INSERT dynamically with only non-None fields
        columns: list[str] = []
        values: list[Any] = []
        for column_name in (
            "email",
            "child_name",
            "male",
            "age",
            "BirthData",
            "type_hair",
            "color_hair",
            "status",
            "error",
            "num_series",
            "phone",
            "date",
            "finish_date",
            "url_to_photo",
            "photo_id_avatar",
            "url_to_audio",
            "url_to_video",
            "ownerMail",
            "promo",
            "gift",
            "oldId",
        ):
            value = getattr(data, column_name)
            if value is not None:
                columns.append(column_name)
                values.append(value)
            else:
                columns.append(column_name)
                values.append(
                    None if column_name in ("finish_date", "photo_id_avatar") else ""
                )

        if not columns:
            logger.warning(
                "No non-None fields to insert into external MySQL product_data"
            )
            return
        placeholders = ", ".join(["%s"] * len(values))
        sql = (
            f"INSERT INTO {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} "
            f"({', '.join(columns)}) VALUES ({placeholders})"
        )
        new_id = await mysql_client.insert_and_get_id(sql, values)
        if new_id:
            order.external_order_id = new_id
            await session.flush()
            await session.commit()
            logger.info(f"Order {order.id} external order_id set to {new_id}")
            # Notify user about external order id if we can find state
            try:
                from sqlalchemy import select as _select
                from src.models.user_state import UserState as _US
                from src.services.orders import OrderService
                from src.utils.texts import (
                    FIRST_ORDER_INFO_TEXT,
                    FIRST_ORDER_INFO_URL,
                    FIRST_ORDER_INFO_BUTTON_TEXT,
                    BANNER_PATH,
                )

                st = (
                    (
                        await session.execute(
                            _select(_US)
                            .where(_US.user_id == order.user_id)
                            .order_by(_US.updated_at.desc())
                        )
                    )
                    .scalars()
                    .first()
                )
                if st:
                    await tg_client.send_message(
                        st.chat_id,
                        f"Ваш заказ {new_id} принят в обработку. Мы отправим видео, как только оно будет готово.",
                        
                    )
                    # If this is user's very first order (excluding current), send informational message
                    try:
                        is_first = await OrderService.is_first_order_excluding(
                            session, order.user_id, order.id
                        )
                    except Exception:
                        is_first = False
                    if is_first:
                        info_markup = {
                            "inline_keyboard": [
                                [
                                    {
                                        "text": FIRST_ORDER_INFO_BUTTON_TEXT,
                                        "url": FIRST_ORDER_INFO_URL,
                                    }
                                ]
                            ]
                        }
                        # Send banner image with caption and button (local file from static_files)
                        try:
                            await tg_client.send_photo(
                                st.chat_id,
                                caption=FIRST_ORDER_INFO_TEXT,
                                reply_markup=info_markup,
                                file_path=BANNER_PATH,
                            )
                        except Exception:
                            # Fallback to text message if sending photo fails
                            await tg_client.send_message(
                                st.chat_id, FIRST_ORDER_INFO_TEXT, reply_markup=info_markup
                            )

                    from src.routers.admin import _read_admin_settings
                    from src.routers.telegram import (
                        _load_screen_with_buttons,
                        _render_screen,
                    )

                    settings_data = _read_admin_settings()
                    start_screen_id = settings_data.get("start_screen_id")
                    if start_screen_id:
                        screen = await _load_screen_with_buttons(
                            session, start_screen_id
                        )

                        await _render_screen(
                            session,
                            chat_id=st.chat_id,
                            user_id=st.user_id,
                            screen=screen,
                            last_message_id=None,
                            show_back=False,
                        )

            except Exception as e:
                logger.exception(
                    "Failed to send Telegram message notification",
                    extra={"order_id": order_id},
                )
    except Exception:
        # Log and rollback on error
        logger.exception(
            "Failed to create external order", extra={"order_id": order_id}
        )
        if session:
            try:
                await session.rollback()
            except Exception:
                pass
    finally:
        if session:
            await session.close()


async def task_update_external_order(order_id: int, fields: dict[str, Any]) -> None:
    """Update external MySQL order by external_order_id if present."""
    session: AsyncSession | None = None
    try:
        session = await _get_session()
        order = await session.get(Order, order_id)
        if not order or not order.external_order_id:
            return
        sets = []
        params: list[Any] = []
        for key, value in fields.items():
            sets.append(f"{key}=%s")
            params.append(value)
        params.append(order.external_order_id)
        if sets:
            await mysql_client.execute(
                f"UPDATE {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} SET {', '.join(sets)} WHERE id=%s",
                params,
            )
    except Exception:
        logger.exception(
            "Failed to update external MySQL order",
            extra={"order_id": order_id, "fields": list(fields.keys())},
        )
    finally:
        if session:
            await session.close()


async def task_check_orders_readiness() -> None:
    """Check external readiness in MySQL and update internal orders.

    - For orders with external_order_id and not COMPLETED, fetch product_data by id
    - If status == 7 (ready) and url_to_video present:
        - create File record with video URL
        - set order.result_file_id and status COMPLETED
        - send video to user in Telegram
    """
    session: AsyncSession | None = None
    try:
        session = await _get_session()
        # Load candidate orders
        candidates = (
            (
                await session.execute(
                    select(Order).where(
                        (Order.external_order_id.is_not(None))
                        & (Order.status != OrderStatus.COMPLETED)
                    )
                )
            )
            .scalars()
            .all()
        )
        if not candidates:
            return
        for order in candidates:
            ext_id = order.external_order_id
            if not ext_id:
                continue
            try:
                row = await mysql_client.fetch_one(
                    f"SELECT id, status, url_to_video FROM {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} WHERE id=%s",
                    (ext_id,),
                )
            except Exception:
                logger.exception(
                    "Failed to fetch external product_data",
                    extra={"external_order_id": ext_id},
                )
                row = None
            if not row:
                continue
            status_val = row.get("status")
            try:
                status_int = int(status_val) if status_val is not None else None
            except Exception:
                status_int = None
            if status_int != 7:
                continue
            video_url = row.get("url_to_video") or None
            if not video_url:
                continue

            # Create File record if not yet linked
            file_obj: File | None = None
            if not order.result_file_id:
                file_obj = File(
                    original_filename="video.mp4",
                    storage_provider="external",
                    bucket="external_url",
                    object_key=video_url,
                    url=video_url,
                    file_type=FileType.VIDEO,
                    mime_type="video/mp4",
                    size_bytes=None,
                )
                session.add(file_obj)
                await session.flush()
                order.result_file_id = file_obj.id
            # Mark completed
            order.status = OrderStatus.COMPLETED
            await session.flush()
            await session.commit()

            # Notify user with video
            try:
                # Find latest UserState to get chat_id
                st = (
                    (
                        await session.execute(
                            select(UserState)
                            .where(UserState.user_id == order.user_id)
                            .order_by(UserState.updated_at.desc())
                        )
                    )
                    .scalars()
                    .first()
                )
                if st and video_url:
                    await tg_client.send_video_with_document(
                        st.chat_id,
                        video_url,
                        caption=f"Ваше видео по заказу №{ext_id} готово!",
                        order_id=ext_id,
                    )
                    # After delivering video, show first screen again

                    from src.routers.admin import _read_admin_settings
                    from src.routers.telegram import (
                        _load_screen_with_buttons,
                        _render_screen,
                    )

                    settings_data = _read_admin_settings()
                    start_screen_id = settings_data.get("start_screen_id")
                    if start_screen_id:
                        screen = await _load_screen_with_buttons(
                            session, start_screen_id
                        )

                        await _render_screen(
                            session,
                            chat_id=st.chat_id,
                            user_id=st.user_id,
                            screen=screen,
                            last_message_id=None,
                            show_back=False,
                        )

            except Exception:
                logger.exception(
                    "Failed to send Telegram video notification",
                    extra={"order_id": order.id},
                )
    except Exception:
        logger.exception("Failed during task_check_orders_readiness batch")
        if session:
            try:
                await session.rollback()
            except Exception:
                pass
    finally:
        if session:
            await session.close()


async def task_is_external_order_ready(external_order_id: int) -> bool:
    """Check readiness of external order by its MySQL id.

    Returns True if status == 5 (ready), otherwise False. Returns False on any error or if not found.
    """
    try:
        row = await mysql_client.fetch_one(
            f"SELECT status FROM {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} WHERE id=%s",
            (external_order_id,),
        )
        if not row:
            return False
        status_val = row.get("status")
        try:
            status_int = int(status_val) if status_val is not None else None
        except Exception:
            status_int = None
        return status_int == 5
    except Exception:
        logger.exception(
            "Failed to check external order readiness",
            extra={"external_order_id": external_order_id},
        )
        return False


async def task_check_single_order(external_order_id: int, chat_id: int) -> None:
    """Проверить конкретный заказ по external_order_id и отправить видео пользователю, если готов.
    
    После отправки видео задача автоматически удаляется из шедулера.

    Args:
        external_order_id: ID заказа во внешней MySQL базе
        chat_id: ID чата пользователя в Telegram
    """
    session: AsyncSession | None = None
    try:
        session = await _get_session()
        try:
            row = await mysql_client.fetch_one(
                f"SELECT id, status, url_to_video FROM {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} WHERE id=%s",
                (external_order_id,),
            )
        except Exception:
            logger.exception(
                "Failed to fetch external product_data",
                extra={"external_order_id": external_order_id},
            )
            row = None

        if not row:
            return

        status_val = row.get("status")
        # Статус может быть строкой "111" или числом 111
        status_str = str(status_val) if status_val is not None else None
        try:
            status_int = int(status_val) if status_val is not None else None
        except Exception:
            status_int = None

        # Если статус = 7 (готово), отправляем видео и останавливаем задачу
        if status_int == 7 or status_str == "7":
            video_url = row.get("url_to_video") or None
            if video_url:
                await tg_client.send_video_with_document(
                    chat_id,
                    video_url,
                    caption=f"Ваше видео по заказу №{external_order_id} готово!",
                    order_id=external_order_id,
                )
                logger.info(
                    f"Sent video and document to chat {chat_id} for order {external_order_id}"
                )
                # Удаляем задачу из шедулера после успешной отправки
                job_id = f"check_order_{external_order_id}_{chat_id}"
                from src.core.main_scheduler import scheduler
                try:
                    scheduler.remove_job(job_id)
                    logger.info(f"Removed scheduled job {job_id} after video delivery")
                except Exception:
                    pass  # Задача может уже не существовать
    except Exception:
        logger.exception(
            "Failed to check single order",
            extra={"external_order_id": external_order_id, "chat_id": chat_id},
        )
    finally:
        if session:
            await session.close()
