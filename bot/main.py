from __future__ import annotations

import asyncio
import contextlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, ErrorEvent

from bot.config import load_config
from bot.db import Database
from bot.handlers import admin, channel, user
from bot.services.styler import Styler
from bot.services.tournament import TournamentService
from bot.ui import PremiumFallbackMiddleware


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    db = Database(cfg.db_path)
    bot = Bot(cfg.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    bot.session.middleware(PremiumFallbackMiddleware())
    styler: Styler | None = None
    timer: asyncio.Task | None = None
    # Everything below is inside try/finally: a failed startup must release the
    # DB thread and sessions, otherwise the process lingers holding file locks.
    try:
        await db.connect()
        me = await bot.get_me()
        if cfg.styler_session and cfg.styler_api_id and cfg.styler_api_hash:
            styler = Styler(cfg.styler_session, cfg.styler_api_id, cfg.styler_api_hash)
            await styler.start()
        else:
            logging.info("STYLER_SESSION not set: channel posts use plain emoji (bots can't post premium ones)")
        svc = TournamentService(bot, db, cfg, me.username, styler)

        dp = Dispatcher(storage=MemoryStorage())
        dp["db"], dp["svc"], dp["cfg"], dp["styler"] = db, svc, cfg, styler
        dp.include_routers(channel.router, user.router, admin.router)

        @dp.errors()
        async def on_error(event: ErrorEvent) -> bool:
            # Last line of defence: log with the update, answer a pressed button
            # so the user isn't left with an endless spinner.
            logging.exception("Unhandled error on update %s", event.update.update_id, exc_info=event.exception)
            call = event.update.callback_query
            if call:
                with contextlib.suppress(Exception):
                    await call.answer("Что-то пошло не так, попробуй ещё раз", show_alert=True)
            return True

        await bot.set_my_commands([
            BotCommand(command="start", description="Главное меню"),
            BotCommand(command="cancel", description="Отменить ввод"),
        ])
        timer = asyncio.create_task(svc.run_timer())
        logging.info("Bot @%s started", me.username)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        if timer:
            timer.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await timer
        if styler:
            await styler.stop()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
