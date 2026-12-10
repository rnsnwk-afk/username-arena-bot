"""Channel auto-connect: the bot registers a channel the moment an admin
promotes it there, and remembers who did it as the channel's owner."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.types import ChatMemberAdministrator, ChatMemberUpdated

from bot import texts
from bot.db import Database
from bot.services.styler import Styler
from bot.services.tournament import TournamentService
from bot.services.tg import tg_call

log = logging.getLogger(__name__)
router = Router(name="channel")


@router.my_chat_member(F.chat.type == "channel")
async def bot_rights_changed(event: ChatMemberUpdated, db: Database, styler: Styler | None = None) -> None:
    chat, who, new = event.chat, event.from_user, event.new_chat_member
    if new.status == ChatMemberStatus.ADMINISTRATOR and isinstance(new, ChatMemberAdministrator):
        missing = []
        if not new.can_post_messages:
            missing.append("публикация сообщений")
        if not new.can_edit_messages:
            missing.append("редактирование сообщений")
        await db.upsert_channel(chat.id, chat.title or str(chat.id), chat.username, who.id)
        log.info("Channel %s (%s) connected by %s", chat.id, chat.title, who.id)
        text = texts.channel_connected(
            chat.title or str(chat.id), missing, await _styler_hint(event, styler)
        )
        await tg_call(lambda: event.bot.send_message(who.id, text), "notify channel connected")
    elif new.status in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED, ChatMemberStatus.MEMBER):
        await db.deactivate_channel(chat.id)
        log.info("Channel %s disconnected (%s)", chat.id, new.status)


async def _styler_hint(event: ChatMemberUpdated, styler: Styler | None) -> str | None:
    """None if premium emoji will work in this channel, else the styler's
    @username that the owner should add as admin."""
    if not styler or not await styler.start():
        return None
    m = await tg_call(lambda: event.bot.get_chat_member(event.chat.id, styler.user_id), "styler rights")
    if m and (m.status == ChatMemberStatus.CREATOR or getattr(m, "can_edit_messages", False)):
        return None
    return styler.me.username or str(styler.user_id)


LEFT = (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED)
IN = (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR, ChatMemberStatus.RESTRICTED)


@router.chat_member(F.chat.type == "channel")
async def subscriber_changed(event: ChatMemberUpdated, db: Database, svc: TournamentService) -> None:
    """Live anti-fraud feed: who joined/left the channel and when."""
    if not await db.get_channel(event.chat.id):
        return
    user_id = event.new_chat_member.user.id
    old, new = event.old_chat_member.status, event.new_chat_member.status
    if new in LEFT and old not in LEFT:
        await svc.on_left_channel(event.chat.id, user_id)
    elif new in IN and old in LEFT:
        await db.record_join(event.chat.id, user_id)


@router.my_chat_member(F.chat.type == "private")
async def bot_blocked(event: ChatMemberUpdated, svc: TournamentService) -> None:
    """User blocked the bot -> no longer counts as "started"; open votes withdrawn.
    Unblocking alone is not enough — they have to press /start again."""
    if event.new_chat_member.status == ChatMemberStatus.KICKED:
        await svc.on_bot_blocked(event.from_user.id)
