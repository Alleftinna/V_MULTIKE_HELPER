import httpx
import io
import json as _json
from typing import Any, Dict

from src.core.config import settings
from src.core.logger import logger


class TelegramClient:
    def __init__(self, token: str):
        self.base_url = f"https://api.telegram.org/bot{token}"
        self._client = httpx.AsyncClient(timeout=None)
        self._offset: int | None = None

    async def send_message(
        self,
        chat_id: int,
        text: str,
        reply_markup: Dict[str, Any] | None = None,
        parse_mode: str = "HTML",
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        r = await self._client.post(f"{self.base_url}/sendMessage", json=payload)
        r.raise_for_status()
        logger.info(
            f"Sent message to {chat_id}: {text}, status: {r.status_code}, response: {r.json()}"
        )
        return r.json()

    async def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: Dict[str, Any] | None = None,
        parse_mode: str = "HTML",
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        r = await self._client.post(f"{self.base_url}/editMessageText", json=payload)
        r.raise_for_status()
        logger.info(
            f"Edited message to {chat_id}: {text}, status: {r.status_code}, response: {r.json()}"
        )
        return r.json()

    async def edit_or_send_text(
        self,
        chat_id: int,
        message_id: int | None,
        text: str,
        reply_markup: Dict[str, Any] | None = None,
        parse_mode: str = "HTML",
        *,
        delete_on_fail: bool = False,
    ) -> int:
        """Try to edit an existing message; on failure send a new one.

        Returns resulting message_id.
        """

        def _mid(resp: Dict[str, Any]) -> int:
            try:
                return int(resp.get("result", {}).get("message_id"))
            except Exception:
                return 0

        if message_id:
            try:
                resp = await self.edit_message_text(
                    chat_id,
                    message_id,
                    text,
                    reply_markup=reply_markup,
                    parse_mode=parse_mode,
                )
                mid = _mid(resp) or int(message_id)
                return mid
            except Exception:
                if delete_on_fail:
                    try:
                        await self.delete_message(chat_id, message_id)
                    except Exception:
                        pass
                resp = await self.send_message(
                    chat_id, text, reply_markup=reply_markup, parse_mode=parse_mode
                )
                return _mid(resp)
        else:
            resp = await self.send_message(
                chat_id, text, reply_markup=reply_markup, parse_mode=parse_mode
            )
            return _mid(resp)

    async def answer_callback(self, callback_query_id: str) -> None:
        await self._client.post(
            f"{self.base_url}/answerCallbackQuery",
            json={"callback_query_id": callback_query_id},
        )

    async def get_updates(self, timeout: int = 30) -> list[dict]:
        params: Dict[str, Any] = {"timeout": timeout}
        if self._offset is not None:
            params["offset"] = self._offset
        r = await self._client.get(f"{self.base_url}/getUpdates", params=params)
        r.raise_for_status()
        data = r.json()
        if not data.get("ok"):
            return []
        updates = data.get("result", [])
        if updates:
            self._offset = updates[-1]["update_id"] + 1
        return updates

    async def send_photo(
        self,
        chat_id: int,
        photo_url: str | None = None,
        caption: str | None = None,
        reply_markup: Dict[str, Any] | None = None,
        parse_mode: str = "HTML",
        *,
        file_path: str | None = None,
    ) -> Dict[str, Any]:
        # If local file path is provided, upload via multipart/form-data
        if file_path:
            try:
                import os as _os
                import mimetypes as _mimes

                fn = _os.path.basename(file_path)
                mime = _mimes.guess_type(fn)[0] or "application/octet-stream"
                form: Dict[str, Any] = {"chat_id": str(chat_id)}
                if caption:
                    form["caption"] = caption
                    form["parse_mode"] = parse_mode
                if reply_markup:
                    form["reply_markup"] = _json.dumps(reply_markup)
                with open(file_path, "rb") as f:
                    files = {"photo": (fn, f, mime)}
                    r = await self._client.post(
                        f"{self.base_url}/sendPhoto", data=form, files=files
                    )
                r.raise_for_status()
                logger.info(
                    f"Sent photo (upload) to {chat_id}: {fn}, status: {r.status_code}, response: {r.json()}"
                )
                return r.json()
            except Exception:
                logger.exception("sendPhoto upload failed, falling back to URL if provided")
                if not photo_url:
                    raise
        # Fallback: send by URL
        payload: Dict[str, Any] = {"chat_id": chat_id, "photo": photo_url}
        if caption:
            payload["caption"] = caption
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup
        r = await self._client.post(f"{self.base_url}/sendPhoto", json=payload)
        logger.info(
            f"Sent photo (url) to {chat_id}: {photo_url}, status: {r.status_code}, response: {r.json()}"
        )
        r.raise_for_status()
        return r.json()

    async def send_video_with_document(
        self,
        chat_id: int,
        video_url: str,
        caption: str,
        order_id: int | None = None,
    ) -> None:
        """Отправить видео как видео и дублировать как документ с инструкцией."""
        VIDEO_FORMAT_HELP_MESSAGE = (
            "Если у вас не открывается видео или неправильный формат, "
            "попробуйте сохранить на устройство файл и открыть через проигрыватель медиа телефона"
        )
        
        try:
            # Отправляем как видео
            await self.send_video(
                chat_id,
                video_url,
                caption=caption,
            )
            logger.info(f"Video sent successfully to chat {chat_id} for order {order_id}")
        except Exception:
            logger.exception(f"Failed to send video to chat {chat_id} for order {order_id}")
        
        try:
            # Дублируем как документ с инструкцией
            document_caption = f"{caption}\n\n{VIDEO_FORMAT_HELP_MESSAGE}"
            await self.send_document(
                chat_id=chat_id,
                file_url=video_url,
                filename=f"video_order_{order_id}.mp4" if order_id else "video.mp4",
                caption=document_caption,
            )
            logger.info(f"Document sent successfully to chat {chat_id} for order {order_id}")
        except Exception:
            logger.exception(f"Failed to send document to chat {chat_id} for order {order_id}")

    async def send_video(
        self,
        chat_id: int,
        video_url: str,
        caption: str | None = None,
        reply_markup: Dict[str, Any] | None = None,
        parse_mode: str = "HTML",
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"chat_id": chat_id, "video": video_url}
        if caption:
            payload["caption"] = caption
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup
        r = await self._client.post(f"{self.base_url}/sendVideo", json=payload)
        try:
            r.raise_for_status()
            logger.info(
                f"Sent video to {chat_id}: {video_url}, status: {r.status_code}, response: {r.json()}"
            )
            return r.json()
        except httpx.HTTPStatusError as exc:
            if exc.response is not None and exc.response.status_code == 400:
                # Fallback: download and upload as file (proxy behavior)
                try:
                    dr = await self._client.get(video_url, follow_redirects=True)
                    dr.raise_for_status()
                    data = dr.content
                    form = {"chat_id": str(chat_id)}
                    if caption:
                        form["caption"] = caption
                        form["parse_mode"] = parse_mode
                    if reply_markup:
                        form["reply_markup"] = _json.dumps(reply_markup)
                    files = {"video": ("video.mp4", io.BytesIO(data), "video/mp4")}
                    rr = await self._client.post(
                        f"{self.base_url}/sendVideo", data=form, files=files
                    )
                    rr.raise_for_status()
                    logger.warning(
                        f"sendVideo by URL failed with 400. Uploaded as file for chat {chat_id}"
                    )
                    return rr.json()
                except Exception:
                    logger.exception("Fallback to upload-as-file failed")
                    raise
            # Re-raise for non-400 errors
            raise

    async def send_audio(
        self,
        chat_id: int,
        audio_url: str,
        caption: str | None = None,
        reply_markup: Dict[str, Any] | None = None,
        parse_mode: str = "HTML",
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"chat_id": chat_id, "audio": audio_url}
        if caption:
            payload["caption"] = caption
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup
        r = await self._client.post(f"{self.base_url}/sendAudio", json=payload)
        logger.info(
            f"Sent audio to {chat_id}: {audio_url}, status: {r.status_code}, response: {r.json()}"
        )
        r.raise_for_status()
        return r.json()

    async def send_document(
        self,
        chat_id: int,
        *,
        file_path: str | None = None,
        file_url: str | None = None,
        filename: str | None = None,
        caption: str | None = None,
        reply_markup: Dict[str, Any] | None = None,
        parse_mode: str = "HTML",
    ) -> Dict[str, Any]:
        if file_path:
            try:
                import os

                fn = filename or os.path.basename(file_path)
                with open(file_path, "rb") as f:
                    form = {"chat_id": str(chat_id)}
                    if caption:
                        form["caption"] = caption
                        form["parse_mode"] = parse_mode
                    if reply_markup:
                        import json as _json

                        form["reply_markup"] = _json.dumps(reply_markup)
                    files = {"document": (fn, f, "application/octet-stream")}
                    r = await self._client.post(
                        f"{self.base_url}/sendDocument", data=form, files=files
                    )
                    r.raise_for_status()
                    return r.json()
            except Exception:
                pass
        payload: Dict[str, Any] = {"chat_id": chat_id, "document": file_url}
        if caption:
            payload["caption"] = caption
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup
        r = await self._client.post(f"{self.base_url}/sendDocument", json=payload)
        logger.info(
            f"Sent document to {chat_id}: {file_url}, status: {r.status_code}, response: {r.json()}"
        )
        r.raise_for_status()
        return r.json()

    async def delete_message(self, chat_id: int, message_id: int) -> None:
        await self._client.post(
            f"{self.base_url}/deleteMessage",
            json={"chat_id": chat_id, "message_id": message_id},
        )


tg_client = TelegramClient(settings.TELEGRAM_BOT_TOKEN)  # type: ignore[attr-defined]
