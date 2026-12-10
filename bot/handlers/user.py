from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot import keyboards as kb
from bot import texts
from bot.services.tg import tg_call
from bot.services.tournament import TournamentService

router = Router(name="user")
router.message.filter(F.chat.type == "private")


class TrackStart(BaseMiddleware):
    """Whoever sends /start becomes a "started" user — the precondition for
    voting. Runs before filters, so every deep link registers the user too."""

    async def __call__(
        self, handler: Callable[[Message, dict[str, Any]], Awaitable[Any]], event: Message, data: dict[str, Any]
    ) -> Any:
        if event.chat.type == "private" and event.from_user and (event.text or "").startswith("/start"):
            u = event.from_user
            await data["db"].upsert_user(u.id, u.username, u.first_name)
        return await handler(event, data)


router.message.outer_middleware(TrackStart())


@router.message(CommandStart(deep_link=True, magic=F.args.regexp(r"^vote_(\d+)_([ab])$")))
async def start_vote(message: Message, command: CommandObject, svc: TournamentService) -> None:
    _, mid, side = command.args.split("_")
    text, back = await svc.vote_via_start(int(mid), side, message.from_user.id)
    await message.answer(text, reply_markup=kb.back_to_battle(back), disable_web_page_preview=True)


@router.message(CommandStart(deep_link=True, magic=F.args.regexp(r"^join_(\d+)$")))
async def start_join(message: Message, command: CommandObject, svc: TournamentService) -> None:
    tid = int(command.args.split("_", 1)[1])
    user = message.from_user
    await message.answer(
        await svc.join(tid, user.id, user.username), reply_markup=kb.back_menu(), disable_web_page_preview=True
    )


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(texts.WELCOME, reply_markup=kb.main_menu())


@router.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(texts.CANCELLED_INPUT, reply_markup=kb.main_menu())


@router.callback_query(F.data == "menu")
async def menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await tg_call(lambda: call.message.edit_text(texts.WELCOME, reply_markup=kb.main_menu()), "menu")
    await call.answer()


@router.callback_query(F.data == "help")
async def help_(call: CallbackQuery) -> None:
    await tg_call(lambda: call.message.edit_text(texts.HOW_IT_WORKS, reply_markup=kb.back_menu()), "help")
    await call.answer()


@router.callback_query(F.data.regexp(r"^v:(\d+):([ab])$"))
async def vote(call: CallbackQuery, svc: TournamentService) -> None:
    _, mid, side = call.data.split(":")
    res = await svc.vote(int(mid), call.from_user.id, side)
    if res.need_start:
        # Opens the bot with ?start=vote_<mid>_<side>; the vote is applied
        # right after the user presses START.
        await call.answer(url=svc.start_vote_link(int(mid), side))
        return
    await call.answer(res.text, show_alert=not res.ok)
