import json
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user_state import UserState
from src.models.users import User
from src.core.logger import logger


def _parse_stack(raw: Optional[str]) -> list[int]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [int(x) for x in data]
    except Exception:
        pass
    return []


def _dump_stack(stack: list[int]) -> str:
    return json.dumps(stack, ensure_ascii=False)


def _parse_map(raw: Optional[str]) -> dict[str, str]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except Exception:
        pass
    return {}


def _dump_map(data: dict[str, str]) -> str:
    return json.dumps(data, ensure_ascii=False)


class StateService:
    @staticmethod
    async def get_or_create(
        session: AsyncSession,
        *,
        tg_user_id: int,
        chat_id: int,
        tg_username: str | None = None,
    ) -> tuple[User, UserState]:
        user: User | None = (
            await session.execute(select(User).where(User.tg_user_id == tg_user_id))
        ).scalar_one_or_none()
        logger.info(f"GETTING USER: {user}")
        if not user:
            user = User(tg_user_id=tg_user_id, is_active=True, tg_username=tg_username)
            session.add(user)
            await session.flush()
        else:
            # Update username if provided and changed
            if tg_username is not None and tg_username != getattr(
                user, "tg_username", None
            ):
                user.tg_username = tg_username
                await session.flush()
        state: UserState | None = (
            await session.execute(select(UserState).where(UserState.user_id == user.id))
        ).scalar_one_or_none()
        if not state:
            state = UserState(user_id=user.id, chat_id=chat_id)
            session.add(state)
            await session.flush()
        await session.commit()
        await session.refresh(user)
        await session.refresh(state)
        return user, state

    @staticmethod
    def get_stack(state: UserState) -> list[int]:
        return _parse_stack(state.screen_stack_json)

    @staticmethod
    async def push_screen(
        session: AsyncSession, state: UserState, screen_id: int
    ) -> None:
        stack = _parse_stack(state.screen_stack_json)
        if state.current_screen_id:
            stack.append(state.current_screen_id)
        state.current_screen_id = screen_id
        state.screen_stack_json = _dump_stack(stack)
        await session.flush()
        await session.commit()

    @staticmethod
    async def pop_screen(session: AsyncSession, state: UserState) -> int | None:
        stack = _parse_stack(state.screen_stack_json)
        if not stack:
            return None
        prev = stack.pop()
        state.current_screen_id = prev
        state.screen_stack_json = _dump_stack(stack)
        await session.flush()
        await session.commit()
        return prev

    @staticmethod
    async def set_current_screen(
        session: AsyncSession, state: UserState, screen_id: int | None
    ) -> None:
        """Set current_screen_id without touching the stack. Useful for in-flow navigation."""
        state.current_screen_id = screen_id
        await session.flush()
        await session.commit()

    @staticmethod
    async def set_promocode(
        session: AsyncSession, state: UserState, promocode_id: int | None
    ) -> None:
        state.promocode_id = promocode_id
        await session.flush()
        await session.commit()

    @staticmethod
    async def set_selected_product(
        session: AsyncSession, state: UserState, product_id: int | None
    ) -> None:
        state.selected_product_id = product_id
        await session.flush()
        await session.commit()

    @staticmethod
    async def set_waiting_answer_key(
        session: AsyncSession, state: UserState, key: str | None
    ) -> None:
        state.waiting_answer_key = key
        await session.flush()
        await session.commit()

    @staticmethod
    async def set_last_message(
        session: AsyncSession, state: UserState, message_id: int | None
    ) -> None:
        state.last_message_id = message_id
        await session.flush()
        await session.commit()

    @staticmethod
    def get_draft_answers(state: UserState) -> dict[str, str]:
        return _parse_map(state.draft_answers_json)

    @staticmethod
    async def set_draft_answer(
        session: AsyncSession, state: UserState, key: str, value: str
    ) -> None:
        data = _parse_map(state.draft_answers_json)
        data[key] = value
        state.draft_answers_json = _dump_map(data)
        await session.flush()
        await session.commit()

    @staticmethod
    async def clear_draft_answers(session: AsyncSession, state: UserState) -> None:
        state.draft_answers_json = None
        await session.flush()
        await session.commit()

    @staticmethod
    async def set_question_index(
        session: AsyncSession, state: UserState, idx: int | None
    ) -> None:
        state.current_question_index = idx
        await session.flush()
        await session.commit()

    @staticmethod
    async def set_search_email(
        session: AsyncSession, state: UserState, email: str | None
    ) -> None:
        state.search_email = email
        await session.flush()
        await session.commit()
