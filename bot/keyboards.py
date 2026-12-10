from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup as Kb

from bot.texts import STATUS, duration_label
from bot.ui import DANGER, PRIMARY, SUCCESS, btn, markup


def main_menu() -> Kb:
    return markup(
        [btn("Новый турнир", "➕", style=SUCCESS, callback_data="new")],
        [btn("Мои турниры", "🏆", style=PRIMARY, callback_data="list"),
         btn("Мои каналы", "🔗", callback_data="chans")],
        [btn("Как это работает", "ℹ️", callback_data="help")],
    )


def back_menu() -> Kb:
    return markup([btn("Меню", "⬅️", callback_data="menu")])


def channels_pick(channels) -> Kb:
    rows = [[btn(c["title"][:40], "🔗", style=PRIMARY, callback_data=f"ch:{c['chat_id']}")] for c in channels]
    rows.append([btn("Отмена", "❌", style=DANGER, callback_data="menu")])
    return markup(*rows)


def skip(cb: str = "skip") -> Kb:
    return markup([btn("Пропустить", "➡️", callback_data=cb)])


DURATIONS = (5, 15, 60, 360, 1440, 0)


def durations() -> Kb:
    btns = [
        btn(duration_label(m), "⏱", callback_data=f"dur:{m}") if m
        else btn("Вручную", "✋", style=PRIMARY, callback_data="dur:0")
        for m in DURATIONS
    ]
    return markup(btns[:3], btns[3:5], btns[5:])


def tournaments_list(ts) -> Kb:
    rows = [[btn(t["title"][:40], STATUS.get(t["status"], ("📝",))[0], callback_data=f"t:{t['id']}")] for t in ts]
    rows.append([btn("Новый турнир", "➕", style=SUCCESS, callback_data="new")])
    rows.append([btn("Меню", "⬅️", callback_data="menu")])
    return markup(*rows)


def tournament_card(t, has_participants: bool) -> Kb:
    tid, st = t["id"], t["status"]
    rows = []
    if st == "draft":
        rows.append([btn("Открыть регистрацию", "📣", style=SUCCESS, callback_data=f"ta:{tid}:reg")])
    if st in ("draft", "registration") and has_participants:
        rows.append([btn("Старт турнира", "▶️", style=SUCCESS, callback_data=f"ta:{tid}:start")])
    if st == "running":
        rows.append([btn("Завершить этап сейчас", "🏁", style=PRIMARY, callback_data=f"ta:{tid}:next")])
    rows.append([btn("Участники", "👥", callback_data=f"ta:{tid}:parts"),
                 btn("Обновить", "🔄", callback_data=f"t:{tid}")])
    if st in ("draft", "registration", "running"):
        rows.append([btn("Отменить турнир", "🚫", style=DANGER, callback_data=f"ta:{tid}:cancel")])
    rows.append([btn("Мои турниры", "⬅️", callback_data="list")])
    return markup(*rows)


def confirm_cancel(tid: int) -> Kb:
    return markup([
        btn("Да, отменить", "🚫", style=DANGER, callback_data=f"ta:{tid}:cancel_ok"),
        btn("Нет", "⬅️", callback_data=f"t:{tid}"),
    ])


def back_to(tid: int) -> Kb:
    return markup([btn("К турниру", "⬅️", callback_data=f"t:{tid}")])


def join(bot_username: str, tid: int) -> Kb:
    return markup([btn("Участвовать", "✋", style=SUCCESS, url=f"https://t.me/{bot_username}?start=join_{tid}")])


def vote(mid: int, a: str, b: str, va: int, vb: int) -> Kb:
    # Blue corner vs red corner, live counters on the buttons.
    return markup([
        btn(f"@{a} · {va}", "🔥", style=PRIMARY, callback_data=f"v:{mid}:a"),
        btn(f"@{b} · {vb}", "💎", style=DANGER, callback_data=f"v:{mid}:b"),
    ])


def back_to_battle(link: str | None) -> Kb | None:
    if not link:
        return None
    return markup([btn("Вернуться к битве", "⚔️", style=PRIMARY, url=link)])
