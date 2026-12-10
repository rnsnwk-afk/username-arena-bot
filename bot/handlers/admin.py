"""Organizer flow: create a tournament, manage participants and stages."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot import keyboards as kb
from bot import texts
from bot.config import Config
from bot.db import Database
from bot.services.tg import tg_call
from bot.ui import e
from bot.services.tournament import TournamentService

router = Router(name="admin")


class NewTournament(StatesGroup):
    title = State()
    prize = State()
    duration = State()


async def _owned(call: CallbackQuery, tid: int, db: Database, cfg: Config):
    t = await db.get_tournament(tid)
    if not t:
        await call.answer(texts.NOT_FOUND, show_alert=True)
        return None
    if t["owner_id"] != call.from_user.id and call.from_user.id not in cfg.admin_ids:
        await call.answer(texts.NOT_OWNER, show_alert=True)
        return None
    return t


async def show_card(target: Message, tid: int, db: Database, svc: TournamentService, *, edit: bool) -> None:
    t = await db.get_tournament(tid)
    n = await db.count_participants(tid)
    text = texts.tournament_card(t, n, svc.join_link(tid))
    markup = kb.tournament_card(t, n >= 2)
    if edit:
        await tg_call(lambda: target.edit_text(text, reply_markup=markup), "edit card")
    else:
        await tg_call(lambda: target.answer(text, reply_markup=markup), "send card")


# ---- lists ------------------------------------------------------------------
@router.callback_query(F.data == "chans")
async def my_channels(call: CallbackQuery, db: Database) -> None:
    chans = await db.user_channels(call.from_user.id)
    if not chans:
        text = texts.NO_CHANNELS
    else:
        text = texts.channels_list(chans)
    await tg_call(
        lambda: call.message.edit_text(text, reply_markup=kb.back_menu(), disable_web_page_preview=True), "channels"
    )
    await call.answer()


@router.callback_query(F.data == "list")
async def my_tournaments(call: CallbackQuery, db: Database, state: FSMContext) -> None:
    await state.clear()
    ts = await db.user_tournaments(call.from_user.id)
    text = texts.tournaments_header(len(ts))
    await tg_call(lambda: call.message.edit_text(text, reply_markup=kb.tournaments_list(ts)), "list")
    await call.answer()


@router.callback_query(F.data.regexp(r"^t:(\d+)$"))
async def card(call: CallbackQuery, db: Database, cfg: Config, svc: TournamentService, state: FSMContext) -> None:
    await state.clear()
    tid = int(call.data[2:])
    if await _owned(call, tid, db, cfg):
        await show_card(call.message, tid, db, svc, edit=True)
        await call.answer()


# ---- creation wizard -------------------------------------------------------
@router.callback_query(F.data == "new")
async def new_start(call: CallbackQuery, db: Database) -> None:
    chans = await db.user_channels(call.from_user.id)
    if not chans:
        await tg_call(lambda: call.message.edit_text(texts.NO_CHANNELS, reply_markup=kb.back_menu()), "new")
    else:
        await tg_call(
            lambda: call.message.edit_text(texts.PICK_CHANNEL, reply_markup=kb.channels_pick(chans)),
            "new",
        )
    await call.answer()


@router.callback_query(F.data.regexp(r"^ch:(-?\d+)$"))
async def new_channel(call: CallbackQuery, db: Database, svc: TournamentService, state: FSMContext) -> None:
    chat_id = int(call.data[3:])
    ch = await db.get_channel(chat_id)
    if not ch or ch["owner_id"] != call.from_user.id or not ch["active"]:
        await call.answer("Канал недоступен.", show_alert=True)
        return
    if not await svc.is_channel_admin(chat_id, call.from_user.id):
        await call.answer("Ты больше не админ этого канала.", show_alert=True)
        return
    await state.set_state(NewTournament.title)
    await state.update_data(channel_id=chat_id)
    await tg_call(lambda: call.message.edit_text(texts.ASK_TITLE), "ask title")
    await call.answer()


@router.message(NewTournament.title, F.text)
async def new_title(message: Message, state: FSMContext) -> None:
    title = message.text.strip()
    if not 1 <= len(title) <= 64:
        await message.answer(texts.TITLE_BAD)
        return
    await state.update_data(title=title)
    await state.set_state(NewTournament.prize)
    await message.answer(texts.ASK_PRIZE, reply_markup=kb.skip("prize_skip"))


async def _ask_duration(message: Message, state: FSMContext, prize: str | None) -> None:
    await state.update_data(prize=prize)
    await state.set_state(NewTournament.duration)
    await message.answer(texts.ASK_DURATION, reply_markup=kb.durations())


@router.message(NewTournament.prize, F.text)
async def new_prize(message: Message, state: FSMContext) -> None:
    prize = message.text.strip()[:200]
    await _ask_duration(message, state, prize)


@router.callback_query(NewTournament.prize, F.data == "prize_skip")
async def new_prize_skip(call: CallbackQuery, state: FSMContext) -> None:
    await _ask_duration(call.message, state, None)
    await call.answer()


@router.callback_query(NewTournament.duration, F.data.regexp(r"^dur:(\d+)$"))
async def new_duration(call: CallbackQuery, state: FSMContext, db: Database, svc: TournamentService) -> None:
    minutes = int(call.data[4:])
    if minutes not in kb.DURATIONS:
        await call.answer()
        return
    data = await state.get_data()
    await state.clear()
    await call.answer("⏳ Публикую регистрацию…")
    await tg_call(
        lambda: call.message.edit_text(
            f"{texts.ASK_DURATION}\n\n{e('✅')} Выбрано: <b>{texts.duration_label(minutes)}</b>"
        ),
        "duration chosen",
    )
    tid = await db.create_tournament(
        call.from_user.id, data["channel_id"], data["title"], data.get("prize"), minutes
    )
    # Participants register themselves via the deep link, so registration
    # opens right away: a post with the "Участвовать" button goes to the channel.
    error = await svc.open_registration(tid)
    if error:
        await call.message.answer(
            texts.action_error(error) + f"\n\nПовтори кнопкой {e('📣')} <b>Открыть регистрацию</b>"
        )
    else:
        await call.message.answer(texts.created(svc.join_link(tid)), disable_web_page_preview=True)
    await show_card(call.message, tid, db, svc, edit=False)


# ---- card actions -----------------------------------------------------------
@router.callback_query(F.data.regexp(r"^ta:(\d+):(\w+)$"))
async def card_action(call: CallbackQuery, db: Database, cfg: Config, svc: TournamentService, state: FSMContext) -> None:
    _, tid_s, action = call.data.split(":")
    tid = int(tid_s)
    t = await _owned(call, tid, db, cfg)
    if not t:
        return

    if action == "parts":
        text = texts.participants_list(t, await db.participants(tid))
        await tg_call(lambda: call.message.edit_text(text, reply_markup=kb.back_to(tid)), "parts")
        await call.answer()
        return

    if action == "cancel":
        await tg_call(
            lambda: call.message.edit_text(
                texts.confirm_cancel(t),
                reply_markup=kb.confirm_cancel(tid),
            ),
            "confirm cancel",
        )
        await call.answer()
        return

    handlers = {
        "reg": svc.open_registration,
        "start": svc.start,
        "next": svc.finish_stage,
        "cancel_ok": svc.cancel,
    }
    if action not in handlers:
        await call.answer()
        return
    await call.answer("⏳ Секунду…")
    error = await handlers[action](tid)
    await call.message.answer(texts.action_error(error) if error else texts.action_done(action))
    await show_card(call.message, tid, db, svc, edit=False)
