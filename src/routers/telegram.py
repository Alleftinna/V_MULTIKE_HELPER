from typing import Any, Dict, List, Tuple

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_session
from src.core.config import settings
from src.integrations.telegram_client import tg_client
from src.integrations.mysql import mysql_client
from src.models.buttons import Button
from src.services.state import StateService
from src.core.logger import logger
from src.core.main_scheduler import scheduler
from src.tasks.external_orders import task_check_single_order
import re

router = APIRouter(prefix="/telegram", tags=["telegram"])


def _is_numeric_text(text: str) -> bool:
    t = (text or "").strip()
    is_numeric = t.isdigit()
    next_ = "далее" in t.lower()
    return is_numeric or next_


def _inline_keyboard(
    buttons: List[Button],
    show_back: bool,
    *,
    page: int = 1,
    per_page_rows: int | None = None,
) -> Dict[str, Any]:
    # Determine if all buttons are numeric
    all_numeric = len(buttons) > 0 and all(_is_numeric_text(b.text) for b in buttons)

    keyboard = _markup_pagination(buttons, page, all_numeric)

    if show_back:
        keyboard.append([{"text": "↩️ Назад", "callback_data": "back"}])
    return {"inline_keyboard": keyboard}


def _get_row_parameters(buttons: List[Button]) -> Tuple[int, int]:
    from src.core.config import settings as app_settings

    row_len = max(1, int(getattr(app_settings, "SCREEN_ROW_LEN", 3)))
    max_rows = max(1, int(getattr(app_settings, "MAX_SCREEN_ROW_COUNT", 4)))
    return row_len, max_rows


def _row_parameters_calculation(
    page: int, buttons: List[Button], row_len: int, max_rows: int
) -> Tuple[int, int, int]:
    rows_per_page = max_rows
    total_rows = (len(buttons) + row_len - 1) // row_len
    total_pages = (total_rows + rows_per_page - 1) // rows_per_page if total_rows else 1
    page = max(1, min(page, total_pages))
    start_row_index = (page - 1) * rows_per_page
    end_row_index = min(start_row_index + rows_per_page, total_rows)
    # Build rows for current page
    start_index = start_row_index * row_len
    end_index = min(end_row_index * row_len, len(buttons))
    return total_pages, start_index, end_index


def _pagination_controls(page: int, total_pages: int) -> List[Dict[str, Any]]:
    # Wrap-around pagination: at edges, loop to the other side
    prev_page = page - 1 if page > 1 else (total_pages if total_pages > 0 else 1)
    next_page = page + 1 if page < total_pages else (1 if total_pages > 0 else 1)
    return [
        {"text": "◀", "callback_data": f"page:{prev_page}"},
        {"text": f"{page}/{total_pages}", "callback_data": "noop"},
        {"text": "▶", "callback_data": f"page:{next_page}"},
    ]


def _markup_pagination(
    buttons: List[Button], page: int, all_numeric: bool
) -> List[List[Dict[str, Any]]]:
    row_len, max_rows = _get_row_parameters(buttons)

    keyboard: List[List[Dict[str, Any]]] = []

    if all_numeric:

        def _numeric_sort_key(b: Button) -> tuple[int, int]:
            txt = (getattr(b, "text", "") or "").strip()
            if txt.isdigit():
                return (0, int(txt))
            # treat "далее" as numeric-like but after real numbers
            if "далее" in txt.lower():
                return (1, 10**9)
            # fallback to order_index
            return (2, int(getattr(b, "order_index", 0) or 0))

        ordered = sorted(buttons, key=_numeric_sort_key)
        total_pages, start_index, end_index = _row_parameters_calculation(
            page, ordered, row_len, max_rows
        )

        page_slice = ordered[start_index:end_index]
        for i in range(0, len(page_slice), row_len):
            row = page_slice[i : i + row_len]
            keyboard.append(
                [{"text": b.text, "callback_data": f"btn:{b.id}"} for b in row]
            )
        # Pagination controls
        if total_pages > 1:
            nav_row: List[Dict[str, Any]] = _pagination_controls(page, total_pages)
            keyboard.append(nav_row)
    else:
        # For non-numeric, one button per row -> row_len=1 in calculations
        total_pages, start_index, end_index = _row_parameters_calculation(
            page, buttons, 1, max_rows
        )
        page_slice = buttons[start_index:end_index]
        for b in page_slice:
            keyboard.append([{"text": b.text, "callback_data": f"btn:{b.id}"}])
        if total_pages > 1:
            nav_row: List[Dict[str, Any]] = _pagination_controls(page, total_pages)
            keyboard.append(nav_row)

    return keyboard





def _build_category_nav_row(
    current_id: int, ids: List[int]
) -> List[Dict[str, Any]] | None:
    """Return a single row with [prev] [i/N] [next]; arrows always shown with wrap-around."""
    if not ids:
        return None
    try:
        total = len(ids)
        # Default to first if current not in list
        idx = ids.index(current_id) if current_id in ids else 0
        prev_id = ids[(idx - 1) % total]
        next_id = ids[(idx + 1) % total]
        row: List[Dict[str, Any]] = []
        row.append({"text": "◀", "callback_data": f"catnav:{prev_id}"})
        row.append({"text": f"{idx+1}/{total}", "callback_data": "noop"})
        row.append({"text": "▶", "callback_data": f"catnav:{next_id}"})
        return row
    except Exception:
        return None




EMAIL_REQUEST_MESSAGE = "Я помогу вам найти ваши видеопоздравления. Отправьте почту, на которую оформлялось поздравление:"
SUPPORT_EMAIL = "info@ostrov-pozdravleniy.ru"
ORDER_NOT_FOUND_BY_EMAIL_MESSAGE = f"Указанный вами email не найден. Проверьте и введите верный. Если вы указали его здесь верно, то вероятно допустили ошибку при оформлении заказа. Свяжитесь с тех поддержкой по email {SUPPORT_EMAIL}"
ORDER_NOT_FOUND_BY_ID_MESSAGE = f"Заказ не найден. Свяжитесь с тех поддержкой по email {SUPPORT_EMAIL}"
ORDER_ERROR_MESSAGE = f"Что то пошло не так. Свяжитесь с тех поддержкой по email {SUPPORT_EMAIL}"
SEARCHING_MESSAGE = "Уже ищу ваши видео, ожидайте."


def _get_email_request_keyboard() -> Dict[str, Any] | None:
    """Создать inline keyboard с кнопкой для запроса email."""
    button_text = settings.TELEGRAM_EMAIL_REQUEST_BUTTON_TEXT
    button_url = settings.TELEGRAM_EMAIL_REQUEST_BUTTON_URL
    
    if not button_url:
        return None
    
    return {
        "inline_keyboard": [
            [
                {
                    "text": button_text,
                    "url": button_url,
                }
            ]
        ]
    }


async def _send_message_with_email_request(
    chat_id: int,
    text: str,
    reply_markup: Dict[str, Any] | None = None,
    parse_mode: str = "HTML",
) -> Dict[str, Any]:
    """Отправить сообщение и отдельно отправить запрос email (если его нет в тексте)."""
    # Отправляем основное сообщение
    result = await tg_client.send_message(
        chat_id,
        text,
        reply_markup=reply_markup,
        parse_mode=parse_mode,
    )
    
    # Отправляем запрос email отдельным сообщением, если его нет в тексте
    if EMAIL_REQUEST_MESSAGE not in text:
        email_keyboard = _get_email_request_keyboard()
        await tg_client.send_message(chat_id, EMAIL_REQUEST_MESSAGE, reply_markup=email_keyboard)
    
    return result


def _is_valid_email(email: str) -> bool:
    """Проверка валидности email."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def _extract_email_from_text(text: str) -> str | None:
    """Извлечь email из текста сообщения."""
    # Паттерн для поиска email в тексте
    email_pattern = r'\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b'
    matches = re.findall(email_pattern, text)
    if matches:
        # Возвращаем первый найденный email
        email = matches[0]
        if _is_valid_email(email):
            return email
    return None


def _truncate_message_with_ellipsis(message: str, max_length: int = 4000) -> str:
    """Обрезать сообщение до max_length символов, вставляя троеточие в середину."""
    if len(message) <= max_length:
        return message
    
    # Вычисляем, сколько символов нужно оставить с каждой стороны
    # Минус длина троеточия "..." (3 символа)
    available_length = max_length - 3
    left_length = available_length // 2
    right_length = available_length - left_length
    
    left_part = message[:left_length]
    right_part = message[-right_length:]
    
    return f"{left_part}...{right_part}"


async def _find_order_by_id(order_id: int) -> Dict[str, Any] | None:
    """Найти заказ по ID во внешней MySQL базе."""
    try:
        row = await mysql_client.fetch_one(
            f"SELECT id, status, url_to_video FROM {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} WHERE id=%s",
            (order_id,),
        )
        return row
    except Exception:
        logger.exception(f"Failed to find order by id: {order_id}")
        return None


async def _process_order_result(
    session: AsyncSession,
    state: Any,
    chat_id: int,
    order_row: Dict[str, Any] | None,
    order_id: int | None = None,
    search_by_id: bool = False,
) -> bool:
    """Обработать результат поиска заказа.
    
    Args:
        search_by_id: True если поиск был по ID, False если по email
    
    Returns:
        True если нужно продолжить обработку (отправить запрос email), False если обработка завершена
    """
    if not order_row:
        # Используем разное сообщение в зависимости от типа поиска
        not_found_message = ORDER_NOT_FOUND_BY_ID_MESSAGE if search_by_id else ORDER_NOT_FOUND_BY_EMAIL_MESSAGE
        await _send_message_with_email_request(chat_id, not_found_message)
        await StateService.set_waiting_answer_key(session, state, None)
        return False
    
    status_val = order_row.get("status")
    # Статус может быть строкой "111" или числом 111
    status_str = str(status_val) if status_val is not None else None
    try:
        status_int = int(status_val) if status_val is not None else None
    except Exception:
        status_int = None
    
    ext_id = order_row.get("id")
    video_url = order_row.get("url_to_video")
    
    # Статус = "7" - готово, отдаем видео
    if status_int == 7 or status_str == "7":
        if video_url:
            await tg_client.send_video_with_document(
                chat_id,
                video_url,
                caption=f"Ваше видео №{ext_id} готово!",
                order_id=ext_id,
            )
        await StateService.set_waiting_answer_key(session, state, None)
        return False
    
    # Статус = "111" - заказ поступил, но не готов, ставим задачу на проверку
    if status_int == 111 or status_str == "111":
        await _send_message_with_email_request(
            chat_id,
            f"Заказ №{ext_id} найден, но видео еще не готово. Мы отправим вам видео, как только оно будет готово.",
        )
        # Добавляем задачу в шедулер для проверки этого заказа
        scheduler.add_job(
            task_check_single_order,
            "interval",
            minutes=settings.CHECK_ORDERS_READINESS_INTERVAL,
            args=[ext_id, chat_id],
            id=f"check_order_{ext_id}_{chat_id}",
            replace_existing=True,
        )
        logger.info(f"Added scheduled job to check order {ext_id} for chat {chat_id}")
        await StateService.set_waiting_answer_key(session, state, None)
        return False
    
    # Статус = "8" - ошибка
    if status_int == 8 or status_str == "8":
        await _send_message_with_email_request(chat_id, ORDER_ERROR_MESSAGE)
        await StateService.set_waiting_answer_key(session, state, None)
        return False
    
    # Другие статусы - сообщаем о неизвестном статусе
    await _send_message_with_email_request(
        chat_id,
        f"Заказ №{ext_id} найден, но его статус: {status_val}. {ORDER_ERROR_MESSAGE}",
    )
    await StateService.set_waiting_answer_key(session, state, None)
    return False


async def _find_orders_by_email(email: str) -> List[Dict[str, Any]]:
    """Найти все заказы по email во внешней MySQL базе."""
    try:
        rows = await mysql_client.fetch_all(
            f"SELECT id, status, url_to_video FROM {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} WHERE email=%s ORDER BY id DESC",
            (email,),
        )
        return rows or []
    except Exception:
        logger.exception(f"Failed to find orders by email: {email}")
        return []


async def _find_orders_by_oldid(oldid: str) -> List[Dict[str, Any]]:
    """Найти все заказы по oldId во внешней MySQL базе."""
    try:
        rows = await mysql_client.fetch_all(
            f"SELECT id, status, url_to_video FROM {settings.MYSQL_TABLE_NAME_PRODUCT_DATA} WHERE oldId=%s ORDER BY id DESC",
            (oldid,),
        )
        return rows or []
    except Exception:
        logger.exception(f"Failed to find orders by oldId: {oldid}")
        return []


async def _process_orders_by_oldid(
    session: AsyncSession,
    state: Any,
    chat_id: int,
    orders: List[Dict[str, Any]],
) -> None:
    """Обработать список заказов по oldId - отдавать готовые сразу, для неготовых создать задачи на проверку."""
    if not orders:
        await _send_message_with_email_request(chat_id, ORDER_NOT_FOUND_BY_ID_MESSAGE)
        await StateService.set_waiting_answer_key(session, state, None)
        return
    
    ready_orders = []
    pending_orders = []
    error_orders = []
    
    for order_row in orders:
        status_val = order_row.get("status")
        status_str = str(status_val) if status_val is not None else None
        try:
            status_int = int(status_val) if status_val is not None else None
        except Exception:
            status_int = None
        
        ext_id = order_row.get("id")
        
        if status_int == 7 or status_str == "7":
            # Готово - добавим в список готовых
            ready_orders.append(order_row)
        elif status_int == 111 or status_str == "111":
            # Не готово - добавим в список ожидающих
            pending_orders.append(order_row)
        elif status_int == 8 or status_str == "8":
            # Ошибка
            error_orders.append(order_row)
    
    # Отправляем готовые заказы сразу
    for order_row in ready_orders:
        ext_id = order_row.get("id")
        video_url = order_row.get("url_to_video")
        if video_url:
            await tg_client.send_video_with_document(
                chat_id,
                video_url,
                caption=f"Ваше видео №{ext_id} готово!",
                order_id=ext_id,
            )
    
    # Для неготовых заказов создаем задачи на проверку
    for order_row in pending_orders:
        ext_id = order_row.get("id")
        scheduler.add_job(
            task_check_single_order,
            "interval",
            minutes=settings.CHECK_ORDERS_READINESS_INTERVAL,
            args=[ext_id, chat_id],
            id=f"check_order_{ext_id}_{chat_id}",
            replace_existing=True,
        )
        logger.info(f"Added scheduled job to check order {ext_id} for chat {chat_id}")
    
    # Формируем сообщение о результатах
    messages = []
    
    if ready_orders:
        ready_count = len(ready_orders)
        messages.append(f"✅ Найдено готовых видео: {ready_count}. Отправляю...")
    
    if pending_orders:
        pending_count = len(pending_orders)
        messages.append(f"⏳ Найдено заказов в обработке: {pending_count}. Отправим видео, как только они будут готовы.")
    
    if error_orders:
        error_count = len(error_orders)
        messages.append(f"❌ Найдено заказов с ошибками: {error_count}.")
    
    if messages:
        message = "\n".join(messages)
        await tg_client.send_message(chat_id, message)
    
    await StateService.set_waiting_answer_key(session, state, None)


async def handle_update(session: AsyncSession, payload: Dict[str, Any]) -> None:
    if "callback_query" in payload:
        cq = payload["callback_query"]
        chat_id: int = cq["message"]["chat"]["id"]
        from_user = cq.get("from", {})
        tg_user_id = from_user.get("id")
        tg_username = from_user.get("username")
        user, state = await StateService.get_or_create(
            session, tg_user_id=tg_user_id, chat_id=chat_id, tg_username=tg_username
        )
        # Обработка callback_query здесь, если нужно
        return

    if "message" in payload:
        try:
            msg = payload["message"]
            chat_id: int = msg["chat"]["id"]
            from_user = msg.get("from", {})
            tg_user_id: int = from_user.get("id")
            tg_username: str | None = from_user.get("username")
            text: str = msg.get("text", "") or ""
            logger.info(f"Received message from {tg_user_id} (chat {chat_id}): {text[:100]}")
            user, state = await StateService.get_or_create(
                session, tg_user_id=tg_user_id, chat_id=chat_id, tg_username=tg_username
            )

            # Обработка /start команды
            if text.startswith("/start"):
                logger.info(f"Processing /start command from user {tg_user_id}")
                parts = text.split(maxsplit=1)
                start_param: str | None = parts[1] if len(parts) > 1 else None
                
                # Случай 1: /start с параметром
                if start_param:
                    start_param = start_param.strip()
                    
                    # Проверяем префикс oldid_
                    if start_param.startswith("oldid_"):
                        oldid_value = start_param[6:]  # Убираем префикс "oldid_"
                        if oldid_value:
                            logger.info(f"Looking for orders with oldId: {oldid_value}")
                            
                            # Отправляем сообщение о начале поиска
                            await tg_client.send_message(chat_id, SEARCHING_MESSAGE)
                            
                            # Ищем все заказы с указанным oldId
                            orders = await _find_orders_by_oldid(oldid_value)
                            
                            # Обрабатываем найденные заказы
                            await _process_orders_by_oldid(session, state, chat_id, orders)
                            return
                        else:
                            logger.warning(f"Empty oldId value in start param: {start_param}")
                    
                    # Пытаемся обработать как ID заказа
                    try:
                        # Пытаемся преобразовать параметр в ID заказа
                        order_id = int(start_param)
                        logger.info(f"Looking for order with id: {order_id}")
                        
                        # Отправляем сообщение о начале поиска
                        await tg_client.send_message(chat_id, SEARCHING_MESSAGE)
                        
                        # Ищем заказ в MySQL базе
                        order_row = await _find_order_by_id(order_id)
                        
                        # Обрабатываем результат поиска заказа (поиск по ID)
                        should_continue = await _process_order_result(
                            session, state, chat_id, order_row, order_id, search_by_id=True
                        )
                        
                        # Если обработка завершена (заказ обработан), не запрашиваем email
                        if not should_continue:
                            return
                        
                        # Отправляем запрос email
                        email_keyboard = _get_email_request_keyboard()
                        await tg_client.send_message(chat_id, EMAIL_REQUEST_MESSAGE, reply_markup=email_keyboard)
                        await StateService.set_waiting_answer_key(session, state, "email")
                        return
                    except ValueError:
                        # Параметр не является числом, обрабатываем как обычный /start
                        logger.info(f"Start param '{start_param}' is not a valid order ID, treating as regular /start")
                    except Exception:
                        logger.exception(f"Error processing start param: {start_param}")
                        # В случае ошибки отправляем запрос email
                        email_keyboard = _get_email_request_keyboard()
                        await tg_client.send_message(chat_id, EMAIL_REQUEST_MESSAGE, reply_markup=email_keyboard)
                        await StateService.set_waiting_answer_key(session, state, "email")
                        return
                
                # Случай 2: /start без параметров
                logger.info(f"Sending email request message to chat {chat_id}")
                email_keyboard = _get_email_request_keyboard()
                await tg_client.send_message(chat_id, EMAIL_REQUEST_MESSAGE, reply_markup=email_keyboard)
                await StateService.set_waiting_answer_key(session, state, "email")
                logger.info(f"Email request sent successfully to chat {chat_id}")
                return

            # Обработка ввода email
            if state.waiting_answer_key == "email":
                email = text.strip()
                
                # Проверка валидности email
                if not _is_valid_email(email):
                    await _send_message_with_email_request(
                        chat_id,
                        f"Указанный вами email не найден. Проверьте и введите верный. Если вы указали его здесь верно, то вероятно допустили ошибку при оформлении заказа. Свяжитесь с тех поддержкой по email {SUPPORT_EMAIL}",
                    )
                    return
                
                # Отправляем сообщение о начале поиска
                await tg_client.send_message(chat_id, SEARCHING_MESSAGE)
                
                # Ищем все заказы по email
                orders = await _find_orders_by_email(email)
                
                if not orders:
                    # Заказы не найдены (поиск по email)
                    await _process_order_result(session, state, chat_id, None, search_by_id=False)
                    return
                
                if len(orders) == 1:
                    # Один заказ - обрабатываем сразу (поиск по email)
                    await _process_order_result(session, state, chat_id, orders[0], search_by_id=False)
                    return
                
                # Несколько заказов - просим ввести ID
                orders_list = "\n".join([f"• Заказ №{order['id']}" for order in orders])
                message = (
                    f"По вашему email найдено несколько заказов:\n\n"
                    f"{orders_list}\n\n"
                    f"Пожалуйста, введите номер (ID) нужного заказа.\n"
                    f"Если вы не знаете номер заказа, напишите на почту {SUPPORT_EMAIL}"
                )
                # Ограничиваем длину сообщения до 4000 символов
                message = _truncate_message_with_ellipsis(message, max_length=4000)
                await _send_message_with_email_request(chat_id, message)
                await StateService.set_waiting_answer_key(session, state, "order_id")
                # Сохраняем список заказов в состоянии через draft_answers_json
                order_ids = [str(order['id']) for order in orders]
                await StateService.set_draft_answer(session, state, "found_order_ids", ",".join(order_ids))
                return
            
            # Обработка ввода ID заказа
            if state.waiting_answer_key == "order_id":
                try:
                    order_id = int(text.strip())
                    
                    # Получаем список найденных заказов
                    found_ids_str = StateService.get_draft_answers(state).get("found_order_ids", "")
                    found_ids = [int(id_str) for id_str in found_ids_str.split(",") if id_str.strip()]
                    
                    if order_id not in found_ids:
                        await _send_message_with_email_request(
                            chat_id,
                            f"Заказ №{order_id} не найден среди ваших заказов. Пожалуйста, введите правильный номер заказа или напишите на почту {SUPPORT_EMAIL}",
                        )
                        return
                    
                    # Отправляем сообщение о начале поиска
                    await tg_client.send_message(chat_id, SEARCHING_MESSAGE)
                    
                    # Ищем заказ по ID
                    order_row = await _find_order_by_id(order_id)
                    await StateService.clear_draft_answers(session, state)
                    await _process_order_result(session, state, chat_id, order_row, order_id, search_by_id=True)
                    return
                except ValueError:
                    # Пользователь ввел не число - возможно, это запрос в поддержку
                    if "поддержк" in text.lower() or "support" in text.lower() or "help" in text.lower():
                        await _send_message_with_email_request(
                            chat_id,
                            f"Обратитесь в техподдержку по email {SUPPORT_EMAIL}",
                        )
                        await StateService.set_waiting_answer_key(session, state, None)
                        await StateService.clear_draft_answers(session, state)
                        return
                    await _send_message_with_email_request(
                        chat_id,
                        f"Пожалуйста, введите номер заказа (число) или напишите на почту {SUPPORT_EMAIL}",
                    )
                    return
                except Exception:
                    logger.exception(f"Error processing order_id input: {text}")
                    await _send_message_with_email_request(
                        chat_id,
                        f"Произошла ошибка. Пожалуйста, попробуйте еще раз или напишите на почту {SUPPORT_EMAIL}",
                    )
                    return

            # Обработка любого сообщения - парсинг email (если нет состояния ожидания ответа)
            if not state.waiting_answer_key:
                # Пытаемся извлечь email из текста
                extracted_email = _extract_email_from_text(text)
                
                if extracted_email:
                    logger.info(f"Extracted email from message: {extracted_email}")
                    # Отправляем сообщение о начале поиска
                    await tg_client.send_message(chat_id, SEARCHING_MESSAGE)
                    
                    # Ищем все заказы по email
                    orders = await _find_orders_by_email(extracted_email)
                    
                    if not orders:
                        # Заказы не найдены (поиск по email)
                        await _process_order_result(session, state, chat_id, None, search_by_id=False)
                        return
                    
                    if len(orders) == 1:
                        # Один заказ - обрабатываем сразу (поиск по email)
                        await _process_order_result(session, state, chat_id, orders[0], search_by_id=False)
                        return
                    
                    # Несколько заказов - просим ввести ID
                    orders_list = "\n".join([f"• Заказ №{order['id']}" for order in orders])
                    message = (
                        f"По вашему email найдено несколько заказов:\n\n"
                        f"{orders_list}\n\n"
                        f"Пожалуйста, введите номер (ID) нужного заказа.\n"
                        f"Если вы не знаете номер заказа, напишите на почту {SUPPORT_EMAIL}"
                    )
                    # Ограничиваем длину сообщения до 4000 символов
                    message = _truncate_message_with_ellipsis(message, max_length=4000)
                    await _send_message_with_email_request(chat_id, message)
                    await StateService.set_waiting_answer_key(session, state, "order_id")
                    # Сохраняем список заказов в состоянии через draft_answers_json
                    order_ids = [str(order['id']) for order in orders]
                    await StateService.set_draft_answer(session, state, "found_order_ids", ",".join(order_ids))
                    return
                else:
                    # Email не найден - отправляем стартовое сообщение
                    email_keyboard = _get_email_request_keyboard()
                    await tg_client.send_message(chat_id, EMAIL_REQUEST_MESSAGE, reply_markup=email_keyboard)
                    await StateService.set_waiting_answer_key(session, state, "email")
                    return

            # Здесь можно добавить обработку других команд и сообщений
        except Exception as e:
            logger.exception(f"Error processing message: {e}")
            return



@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
    x_tg_secret_custom: str | None = Header(default=None, alias="X-TG-SECRET"),
    x_tg_secret_official: str | None = Header(
        default=None, alias="X-Telegram-Bot-Api-Secret-Token"
    ),
):
    configured_secret = getattr(request.app.state, "TG_WEBHOOK_SECRET", None)
    provided_secret = x_tg_secret_custom or x_tg_secret_official
    if configured_secret and provided_secret != configured_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid secret"
        )
    payload: Dict[str, Any] = await request.json()
    await handle_update(session, payload)
    return {"ok": True}


async def start_polling(app) -> None:
    if not settings.TELEGRAM_POLLING_ENABLED:
        return
    timeout = settings.TELEGRAM_LONG_POLL_TIMEOUT
    from src.core.database import AsyncSessionLocal

    while True:
        try:
            updates = await tg_client.get_updates(timeout=timeout)
            if not updates:
                continue
            async with AsyncSessionLocal() as session:
                for upd in updates:
                    await handle_update(session, upd)
        except Exception:
            # swallow errors to continue polling
            continue
