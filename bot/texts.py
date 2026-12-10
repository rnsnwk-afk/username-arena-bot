"""All user-facing strings (Russian, HTML parse mode).

Layout conventions:
  * header line: premium emoji + bold CAPS title, a subtitle in italics;
  * facts are grouped in <blockquote>, long lists in <blockquote expandable>;
  * every user-provided value (titles, prizes, channel names) goes through `h()`.
"""
from __future__ import annotations

from html import escape

from bot.ui import LINE, bar, e, pct, plural


def h(value) -> str:
    return escape(str(value or ""))


def at(username: str) -> str:
    return "@" + username


def b_at(username: str) -> str:
    return f"<b>@{h(username)}</b>"


def duration_label(minutes: int) -> str:
    if minutes == 0:
        return "вручную"
    if minutes % 1440 == 0:
        return plural(minutes // 1440, "сутки", "суток", "суток")
    if minutes % 60 == 0:
        return f"{minutes // 60} ч"
    return f"{minutes} мин"


def channel_link(t) -> str:
    title = h(t["channel_title"])
    if t["channel_username"]:
        return f'<a href="https://t.me/{h(t["channel_username"])}">{title}</a>'
    return f"<b>{title}</b>"


STATUS = {
    "draft": ("📝", "Черновик"),
    "registration": ("📣", "Идёт регистрация"),
    "running": ("⚔️", "Идут битвы"),
    "finished": ("🏁", "Завершён"),
    "cancelled": ("🚫", "Отменён"),
}


def status_line(t) -> str:
    icon, label = STATUS.get(t["status"], ("•", t["status"]))
    extra = f" · этап {t['stage']}" if t["status"] == "running" else ""
    return f"{e(icon)} <b>{label}</b>{extra}"


# ---- private chat -----------------------------------------------------------
WELCOME = (
    f"{e('🏆')} <b>USERNAME ARENA</b>\n"
    "<i>турниры юзернеймов в твоём канале</i>\n\n"
    f"<blockquote>{e('⚔️')} Битвы один на один\n"
    f"{e('🗳')} Голосуют подписчики канала\n"
    f"{e('👑')} Победитель забирает награду</blockquote>\n\n"
    f"{e('👇')} Выбери действие"
)

HOW_IT_WORKS = (
    f"{e('ℹ️')} <b>КАК ЭТО РАБОТАЕТ</b>\n\n"
    f"<blockquote><b>1. Подключи канал</b>\n"
    "Добавь бота админом с правами <i>публикации</i> и <i>редактирования</i> — канал подключится сам.\n\n"
    "<b>2. Создай турнир</b>\n"
    "Название, награда и длительность этапа — три шага.\n\n"
    "<b>3. Собери участников</b>\n"
    "В канал уйдёт пост с кнопкой «Участвовать», а ты получишь ссылку-приглашение. "
    "Участник жмёт — бот записывает его юзернейм.\n\n"
    "<b>4. Битвы</b>\n"
    "Пары, голосование кнопками. Нечётный участник проходит без боя, ничья решается жребием.\n\n"
    "<b>🛡 Антинакрутка</b>\n"
    "Голосуют только подписчики канала, запустившие бота. Один голос на битву, без переголосования. "
    "Отписался или заблокировал бота — голос снимается. Перед подсчётом все голоса перепроверяются.\n\n"
    "<b>5. Финал</b>\n"
    f"Бот объявит чемпиона в канале и поздравит его лично.</blockquote>\n\n"
    "<code>/cancel</code> — выйти из любого шага"
)

NO_CHANNELS = (
    f"{e('🔗')} <b>НЕТ ПОДКЛЮЧЁННЫХ КАНАЛОВ</b>\n\n"
    "<blockquote>Добавь бота <b>администратором</b> в свой канал\n"
    f"{e('✅')} публикация сообщений\n"
    f"{e('✅')} редактирование сообщений</blockquote>\n\n"
    "Канал появится здесь автоматически."
)


def channels_list(chans) -> str:
    lines = []
    for c in chans:
        name = h(c["title"])
        if c["username"]:
            name = f'<a href="https://t.me/{h(c["username"])}">{name}</a>'
        lines.append(f"{e('✅')} {name}")
    return f"{e('🔗')} <b>ТВОИ КАНАЛЫ</b>\n\n<blockquote>" + "\n".join(lines) + "</blockquote>"


PICK_CHANNEL = f"{e('🏆')} <b>НОВЫЙ ТУРНИР</b> · шаг 1/4\n\nВ каком канале проводим?"
ASK_TITLE = (
    f"{e('✏️')} <b>НОВЫЙ ТУРНИР</b> · шаг 2/4\n\n"
    "Придумай название\n<i>до 64 символов, например «Битва четырёхбуквенных»</i>"
)
ASK_PRIZE = (
    f"{e('🎁')} <b>НОВЫЙ ТУРНИР</b> · шаг 3/4\n\n"
    "Какая награда победителю?\n<i>например «NFT-подарок» или «500 ⭐» — можно пропустить</i>"
)
ASK_DURATION = (
    f"{e('⏱')} <b>НОВЫЙ ТУРНИР</b> · шаг 4/4\n\n"
    "Сколько длится один этап?\n<i>по таймеру этап закроется сам, «вручную» — кнопкой</i>"
)
CANCELLED_INPUT = f"{e('❌')} Отменил. Главное меню — /start"
NOT_OWNER = "Это не твой турнир."
NOT_FOUND = "Турнир не найден."
TITLE_BAD = f"{e('⚠️')} Название должно быть от 1 до 64 символов."


def tournaments_header(n: int) -> str:
    if not n:
        return f"{e('🏆')} <b>ТВОИ ТУРНИРЫ</b>\n\nПока пусто — создай первый!"
    return f"{e('🏆')} <b>ТВОИ ТУРНИРЫ</b>\n\n<i>{plural(n, 'турнир', 'турнира', 'турниров')}</i>"


def created(link: str) -> str:
    return (
        f"{e('🚀')} <b>ТУРНИР СОЗДАН</b>\n\n"
        f"{e('📣')} Пост регистрации уже в канале.\n\n"
        f"{e('🔗')} <b>Ссылка для участников</b>\n<code>{h(link)}</code>\n"
        "<i>нажми, чтобы скопировать, и кидай куда угодно</i>\n\n"
        f"Набралось участников — жми {e('▶️')} <b>Старт</b>"
    )


def tournament_card(t, participants: int, join_link: str) -> str:
    text = (
        f"{e('🏆')} <b>{h(t['title'])}</b>  <code>#{t['id']}</code>\n"
        f"{status_line(t)}\n\n"
        f"<blockquote>{e('🔗')} Канал: {channel_link(t)}\n"
        f"{e('🎁')} Награда: <b>{h(t['prize']) or '—'}</b>\n"
        f"{e('⏱')} Этап: <b>{duration_label(t['stage_minutes'])}</b>\n"
        f"{e('👥')} Участников: <b>{participants}</b></blockquote>"
    )
    if t["status"] == "registration":
        text += f"\n\n{e('🔗')} <b>Ссылка для участников</b>\n<code>{h(join_link)}</code>"
    if t["winner"]:
        text += f"\n\n{e('👑')} Чемпион: {b_at(t['winner'])}"
    return text


def participants_list(t, rows) -> str:
    if not rows:
        return f"{e('👥')} <b>УЧАСТНИКИ</b>\n\nПока никого — поделись ссылкой-приглашением."
    lines = []
    for p in rows:
        if t["winner"] and p["username"].lower() == t["winner"].lower():
            lines.append(f"{e('👑')} {b_at(p['username'])}")
        elif p["out_stage"]:
            lines.append(f"{e('❌')} <s>@{h(p['username'])}</s> <i>· этап {p['out_stage']}</i>")
        else:
            lines.append(f"{e('✅')} @{h(p['username'])}")
    tag = "<blockquote expandable>" if len(lines) > 12 else "<blockquote>"
    return (
        f"{e('👥')} <b>УЧАСТНИКИ</b> · {len(rows)}\n<i>{h(t['title'])}</i>\n\n"
        f"{tag}" + "\n".join(lines) + "</blockquote>"
    )


def confirm_cancel(t) -> str:
    return (
        f"{e('⚠️')} <b>ОТМЕНИТЬ ТУРНИР?</b>\n\n"
        f"<blockquote>{e('🏆')} {h(t['title'])}</blockquote>\n\n"
        "Открытые битвы закроются, это нельзя вернуть."
    )


def action_done(kind: str) -> str:
    return {
        "reg": f"{e('📣')} Пост регистрации опубликован в канале",
        "start": f"{e('🚀')} <b>Турнир запущен!</b> Первые битвы уже в канале",
        "next": f"{e('🏁')} Этап завершён, итоги в канале",
        "cancel_ok": f"{e('🚫')} Турнир отменён",
    }[kind]


def action_error(error: str) -> str:
    return f"{e('⚠️')} {h(error)}"


def channel_connected(title: str, missing: list[str], styler_hint: str | None = None) -> str:
    text = f"{e('✅')} <b>КАНАЛ ПОДКЛЮЧЁН</b>\n\n<blockquote>{e('🔗')} {h(title)}</blockquote>"
    if missing:
        text += (
            f"\n\n{e('⚠️')} <b>Не хватает прав:</b> " + ", ".join(missing)
            + "\n<i>без них бот не сможет публиковать битвы</i>"
        )
    else:
        text += f"\n\nСоздавай турнир: /start → {e('➕')} <b>Новый турнир</b>"
    if styler_hint:
        text += (
            f"\n\n{e('💎')} <b>Премиум-эмодзи в постах</b>\n"
            f"<blockquote>Боты не могут публиковать их в каналах. Добавь @{h(styler_hint)} админом "
            "с правом <i>редактирования сообщений</i> — он будет подставлять анимированные эмодзи "
            "в посты бота.</blockquote>"
        )
    return text


# ---- registration (join via link) ---------------------------------------------
def join_ok(t, username: str) -> str:
    return (
        f"{e('🎉')} <b>ТЫ В ТУРНИРЕ!</b>\n\n"
        f"<blockquote>{e('🏆')} {h(t['title'])}\n"
        f"{e('👤')} Твой ник: {b_at(username)}"
        + (f"\n{e('🎁')} Награда: <b>{h(t['prize'])}</b>" if t["prize"] else "")
        + f"</blockquote>\n\n{e('🔔')} Следи за битвами в канале {channel_link(t)}"
    )


def join_already(username: str) -> str:
    return f"{e('✅')} Ты уже участвуешь как {b_at(username)}"


def join_fail(reason: str) -> str:
    return f"{e('⚠️')} {reason}"


JOIN_CLOSED = "<b>Регистрация закрыта.</b> Следующий турнир не пропусти!"
JOIN_NO_USERNAME = (
    "<b>У тебя нет юзернейма.</b>\nУстанови его в <i>Настройки → Имя пользователя</i> "
    "и открой ссылку ещё раз."
)
JOIN_NOT_SUBSCRIBED = "<b>Сначала подпишись на канал турнира</b>, потом открой ссылку ещё раз."
JOIN_FULL = "<b>Мест нет</b> — достигнут лимит участников."
JOIN_TAKEN = "<b>Этот юзернейм уже зарегистрирован.</b>"


# ---- voting (DM) ------------------------------------------------------------------
def vote_counted(t, chosen: str, other: str) -> str:
    return (
        f"{e('🗳')} <b>ГОЛОС ЗАСЧИТАН</b>\n\n"
        f"<blockquote>{e('🏆')} {h(t['title'])}\n"
        f"{e('✅')} Ты за {b_at(chosen)}\n"
        f"{e('❌')} против @{h(other)}</blockquote>\n\n"
        f"{e('⚡')} Теперь кнопки в канале работают для тебя сразу.\n"
        "<i>Голос снимется, если отпишешься от канала или заблокируешь бота.</i>"
    )


def vote_failed(reason: str) -> str:
    return f"{e('⚠️')} <b>Голос не засчитан</b>\n\n<blockquote>{h(reason)}</blockquote>"


# ---- channel posts --------------------------------------------------------------
def registration_post(t, names: list[str], open_: bool) -> str:
    facts = []
    if t["prize"]:
        facts.append(f"{e('🎁')} Награда: <b>{h(t['prize'])}</b>")
    facts.append(f"{e('👥')} Участников: <b>{len(names)}</b>")
    facts.append(f"{e('⏱')} Этап: <b>{duration_label(t['stage_minutes'])}</b>")
    if open_:
        return (
            f"{e('📣')} <b>РЕГИСТРАЦИЯ ОТКРЫТА</b>\n"
            f"{e('🏆')} <b>{h(t['title'])}</b>\n\n"
            "<blockquote>" + "\n".join(facts) + "</blockquote>\n\n"
            f"{e('✋')} Жми <b>«Участвовать»</b> — бот запишет тебя с твоим юзернеймом.\n"
            "<i>Дальше битвы один на один, голосуют подписчики канала.</i>"
        )
    roster = ", ".join(f"@{h(n)}" for n in names) or "—"
    return (
        f"{e('🔒')} <b>РЕГИСТРАЦИЯ ЗАКРЫТА</b>\n"
        f"{e('🏆')} <b>{h(t['title'])}</b>\n\n"
        "<blockquote>" + "\n".join(facts) + "</blockquote>\n\n"
        f"{e('👥')} <b>Участники</b>\n<blockquote expandable>{roster}</blockquote>\n\n"
        f"{e('⚔️')} Первые битвы уже начинаются!"
    )


def stage_header(t, title: str, matches: int, byes: list[str], until: str | None) -> str:
    text = (
        f"{e('⚔️')} <b>{title.upper()}</b>\n"
        f"<i>{h(t['title'])}</i>\n\n"
        f"<blockquote>{e('🔥')} {plural(matches, 'битва', 'битвы', 'битв')}"
    )
    if byes:
        text += f"\n{e('⚡')} Без боя проходит: " + ", ".join(b_at(x) for x in byes)
    if t["prize"]:
        text += f"\n{e('🎁')} На кону: <b>{h(t['prize'])}</b>"
    text += "</blockquote>\n\n"
    if until:
        text += f"{e('⏳')} Голосование до <b>{until}</b>\n"
    return text + f"{e('👇')} Голосуй под каждой битвой"


def match_post(t, title: str, num: int, total: int, a: str, b: str, until: str | None) -> str:
    text = (
        f"{e('⚔️')} <b>{title.upper()}</b> · битва {num}/{total}\n"
        f"<i>{h(t['title'])}</i>\n\n"
        f"<blockquote>{e('🔥')} {b_at(a)}\n"
        f"         <b>VS</b>\n"
        f"{e('💎')} {b_at(b)}</blockquote>\n\n"
        f"{e('🗳')} Какой юзернейм сильнее? Голосуй {e('👇')}\n"
        f"<i>{e('🔒')} голос только для подписчиков, запустивших бота</i>"
    )
    if until:
        text += f"\n{e('⏳')} Итоги: <b>{until}</b>"
    return text


def match_result(
    t, title: str, num: int, a: str, b: str, va: int, vb: int, winner: str, lot: bool, removed: int = 0
) -> str:
    total = va + vb

    def side(name: str, votes: int) -> str:
        won = name == winner
        head = f"{e('🏆')} {b_at(name)}" if won else f"{e('❌')} <s>@{h(name)}</s>"
        return f"{head}\n<code>{bar(votes, total)}</code> {votes} · {pct(votes, total)}%"

    text = (
        f"{e('🏁')} <b>{title.upper()}</b> · битва {num} — итог\n"
        f"<i>{h(t['title'])}</i>\n\n"
        f"<blockquote>{side(a, va)}\n\n{side(b, vb)}</blockquote>\n\n"
        f"{e('➡️')} Дальше проходит {b_at(winner)}"
    )
    if lot:
        text += "\n🎲 <i>Ничья — победитель определён жребием</i>"
    if removed:
        text += (
            f"\n🛡 <i>Антинакрутка: снято {plural(removed, 'голос', 'голоса', 'голосов')}"
            " (отписка от канала или блокировка бота)</i>"
        )
    return text


def stage_summary(t, title: str, winners: list[str], next_title: str) -> str:
    rows = "\n".join(f"{e('✅')} {b_at(w)}" for w in winners)
    tag = "<blockquote expandable>" if len(winners) > 12 else "<blockquote>"
    return (
        f"{e('📊')} <b>{title.upper()} ЗАВЕРШЁН</b>\n"
        f"<i>{h(t['title'])}</i>\n\n"
        f"Дальше проходят — <b>{len(winners)}</b>:\n{tag}{rows}</blockquote>\n\n"
        f"{e('⚔️')} Следующий этап: <b>{next_title}</b>"
    )


def champion_post(t, winner: str, runner_up: str | None) -> str:
    facts = [f"{e('🥇')} Победитель — {b_at(winner)}"]
    if runner_up:
        facts.append(f"{e('🥈')} Финалист — @{h(runner_up)}")
    if t["prize"]:
        facts.append(f"{e('🎁')} Награда — <b>{h(t['prize'])}</b>")
    return (
        f"{e('👑')} <b>ЧЕМПИОН ТУРНИРА</b> {e('👑')}\n"
        f"<i>«{h(t['title'])}»</i>\n\n"
        f"{e('🏆')} <b>@{h(winner)}</b>\n"
        f"{LINE}\n"
        "<blockquote>" + "\n".join(facts) + "</blockquote>\n\n"
        f"{e('🎉')} Спасибо всем, кто голосовал!"
    )


def winner_dm(t) -> str:
    text = (
        f"{e('👑')} <b>ПОЗДРАВЛЯЕМ, ТЫ ЧЕМПИОН!</b>\n\n"
        f"<blockquote>{e('🏆')} {h(t['title'])}"
    )
    if t["prize"]:
        text += f"\n{e('🎁')} Награда: <b>{h(t['prize'])}</b>"
    text += "</blockquote>"
    if t["prize"]:
        text += f"\n\n{e('🤝')} Организатор свяжется с тобой для вручения."
    return text


def owner_finished(t, winner: str) -> str:
    return (
        f"{e('🏁')} <b>ТУРНИР ЗАВЕРШЁН</b>\n\n"
        f"<blockquote>{e('🏆')} {h(t['title'])}\n{e('👑')} Чемпион: {b_at(winner)}</blockquote>"
        + (f"\n\n{e('🎁')} Не забудь вручить награду: <b>{h(t['prize'])}</b>" if t["prize"] else "")
    )


def owner_post_failed(n: int) -> str:
    return f"{e('⚠️')} <b>{plural(n, 'битву', 'битвы', 'битв')} не удалось опубликовать.</b>\nПроверь права бота в канале."


def cancelled_match(t, title: str, num: int, a: str, b: str) -> str:
    return (
        f"{e('🚫')} <b>{title.upper()}</b> · битва {num}\n<i>{h(t['title'])}</i>\n\n"
        f"<blockquote>@{h(a)}  VS  @{h(b)}</blockquote>\n\n"
        "Турнир отменён организатором."
    )
