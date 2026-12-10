"""Send every message template to a chat — visual check + HTML validation by Telegram.
Usage: python -m tests.preview <chat_id>"""
import asyncio
import sys

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties

from bot import keyboards as kb
from bot import texts
from bot.config import load_config
from bot.ui import PremiumFallbackMiddleware

T = {"id": 7, "title": "Битва четырёхбуквенных", "prize": "NFT-подарок «Plush Pepe»", "stage_minutes": 60,
     "status": "registration", "stage": 0, "winner": None, "channel_title": "Username Arena",
     "channel_username": "telegram"}
LINK = "https://t.me/UsernameArena6653bot?start=join_7"
NAMES = ["alpha", "bravo", "charlie", "delta", "echo"]


async def main(chat_id: int) -> None:
    cfg = load_config()
    bot = Bot(cfg.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    bot.session.middleware(PremiumFallbackMiddleware())
    running = {**T, "status": "running", "stage": 2}
    finished = {**T, "status": "finished", "winner": "alpha"}
    parts = [{"username": n, "out_stage": (1 if n in ("delta", "echo") else None)} for n in NAMES]
    samples = [
        ("Главное меню", texts.WELCOME, kb.main_menu()),
        ("Как это работает", texts.HOW_IT_WORKS, kb.back_menu()),
        ("Мастер: шаг 4", texts.ASK_DURATION, kb.durations()),
        ("Турнир создан", texts.created(LINK), None),
        ("Карточка: регистрация", texts.tournament_card(T, 5, LINK), kb.tournament_card(T, True)),
        ("Карточка: идут битвы", texts.tournament_card(running, 5, LINK), kb.tournament_card(running, True)),
        ("Участники", texts.participants_list(finished, parts), kb.back_to(7)),
        ("Канал подключён", texts.channel_connected("Username Arena", []), None),
        ("Регистрация: успех", texts.join_ok(T, "alpha"), None),
        ("Пост: регистрация открыта", texts.registration_post(T, NAMES, True), kb.join("UsernameArena6653bot", 7)),
        ("Пост: регистрация закрыта", texts.registration_post(T, NAMES, False), None),
        ("Пост: начало этапа", texts.stage_header(T, "Полуфинал", 2, ["echo"], "08.12 18:00"), None),
        ("Пост: битва", texts.match_post(T, "Полуфинал", 1, 2, "alpha", "bravo", "08.12 18:00"),
         kb.vote(1, "alpha", "bravo", 12, 9)),
        ("Пост: итог битвы", texts.match_result(T, "Полуфинал", 1, "alpha", "bravo", 12, 9, "alpha", False), None),
        ("Пост: ничья", texts.match_result(T, "Финал", 1, "alpha", "charlie", 5, 5, "alpha", True), None),
        ("Пост: итоги этапа", texts.stage_summary(T, "Полуфинал", ["alpha", "charlie"], "Финал"), None),
        ("Пост: чемпион", texts.champion_post(finished, "alpha", "charlie"), None),
        ("ЛС победителю", texts.winner_dm(finished), None),
    ]
    for label, text, markup in samples:
        try:
            await bot.send_message(chat_id, f"<i>· {label} ·</i>")
            await bot.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True)
            print("OK  ", label)
        except Exception as err:
            print("FAIL", label, err)
        await asyncio.sleep(1.2)
    await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1])))
