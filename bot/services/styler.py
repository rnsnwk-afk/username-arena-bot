"""Premium emoji in channel posts.

Telegram silently strips custom emoji from messages that *bots* post in
channels (in private chats they work). Inline buttons, on the other hand, can
only be attached by a bot. So posts are made in two steps:

  1. the bot publishes the post with buttons (plain emoji fallback);
  2. a Premium account that is an admin of the channel (the "styler", usually
     the channel owner) immediately edits the text of that same post with
     custom-emoji entities. reply_markup is not sent, so the bot's buttons
     stay, and later markup-only edits by the bot keep the styled text.

Whenever the bot rewrites a post's text (results, counters), it is styled
again. Every failure here is non-fatal: the post just keeps plain emoji.
"""
from __future__ import annotations

import asyncio
import logging
import time
from html.parser import HTMLParser
from typing import Any

from telethon import TelegramClient
from telethon.errors import MessageNotModifiedError
from telethon.tl import types as tl

log = logging.getLogger(__name__)


def utf16_len(text: str) -> int:
    """Telegram offsets are in UTF-16 code units (an emoji is 2)."""
    return len(text.encode("utf-16-le")) // 2


_SIMPLE = {
    "b": tl.MessageEntityBold, "strong": tl.MessageEntityBold,
    "i": tl.MessageEntityItalic, "em": tl.MessageEntityItalic,
    "u": tl.MessageEntityUnderline, "s": tl.MessageEntityStrike,
    "code": tl.MessageEntityCode, "tg-spoiler": tl.MessageEntitySpoiler,
}


class _Parser(HTMLParser):
    """Our Bot-API HTML -> (plain text, MTProto entities). Telethon's own HTML
    parser knows neither <tg-emoji> nor <blockquote expandable>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.pos = 0
        self.entities: list[Any] = []
        self.stack: list[tuple[str, int, dict[str, Any]]] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "br":
            self.handle_data("\n")
            return
        self.stack.append((tag, self.pos, dict(attrs)))

    def handle_data(self, data: str) -> None:
        self.parts.append(data)
        self.pos += utf16_len(data)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                _, start, attrs = self.stack.pop(i)
                self._emit(tag, start, attrs)
                return

    def _emit(self, tag: str, start: int, attrs: dict[str, Any]) -> None:
        length = self.pos - start
        if length <= 0:
            return
        if tag == "tg-emoji" and attrs.get("emoji-id"):
            self.entities.append(tl.MessageEntityCustomEmoji(start, length, int(attrs["emoji-id"])))
        elif tag == "a" and attrs.get("href"):
            self.entities.append(tl.MessageEntityTextUrl(start, length, attrs["href"]))
        elif tag == "blockquote":
            self.entities.append(tl.MessageEntityBlockquote(start, length, collapsed=("expandable" in attrs) or None))
        elif tag == "pre":
            self.entities.append(tl.MessageEntityPre(start, length, attrs.get("language", "")))
        elif tag in _SIMPLE:
            self.entities.append(_SIMPLE[tag](start, length))

    def finish(self) -> tuple[str, list[Any]]:
        self.close()
        while self.stack:
            tag, start, attrs = self.stack.pop()
            self._emit(tag, start, attrs)
        self.entities.sort(key=lambda e: (e.offset, -e.length))
        return "".join(self.parts), self.entities


def html_to_entities(html: str) -> tuple[str, list[Any]]:
    p = _Parser()
    p.feed(html)
    return p.finish()


class Styler:
    def __init__(self, session: str, api_id: int, api_hash: str) -> None:
        self.session, self.api_id, self.api_hash = session, api_id, api_hash
        self.client: TelegramClient | None = None
        self.me: Any = None
        self._lock = asyncio.Lock()
        self._retry_at = 0.0  # after a failure, try again later instead of giving up forever

    @property
    def user_id(self) -> int | None:
        return self.me.id if self.me else None

    async def start(self) -> bool:
        if self.client and self.client.is_connected() and self.me and getattr(self.me, "premium", False):
            return True
        if time.monotonic() < self._retry_at:
            return False
        self.client = self.client or TelegramClient(
            self.session, self.api_id, self.api_hash, receive_updates=False
        )
        try:
            await self.client.connect()
            if not await self.client.is_user_authorized():
                raise RuntimeError("session is not authorized")
            self.me = await self.client.get_me()
        except Exception as e:
            log.warning("Styler account unavailable (%s): plain emoji for now, retry in 60s", e)
            self._retry_at = time.monotonic() + 60
            return False
        if not getattr(self.me, "premium", False):
            log.warning("Styler @%s has no Premium: plain emoji for now, recheck in 10 min", self.me.username)
            self._retry_at = time.monotonic() + 600
            return False
        log.info("Styler account: @%s (Premium) — premium emoji in channel posts on", self.me.username)
        return True

    async def _peer(self, chat_id: int):
        try:
            return await self.client.get_input_entity(chat_id)
        except ValueError:
            await self.client.get_dialogs(limit=200)  # fill the entity cache once
            return await self.client.get_input_entity(chat_id)

    async def restyle(self, chat_id: int, message_id: int, html: str) -> bool:
        if "<tg-emoji" not in html:
            return False
        text, entities = html_to_entities(html)
        async with self._lock:
            for attempt in (1, 2):
                if not await self.start():
                    return False
                try:
                    peer = await self._peer(chat_id)
                    try:
                        await self.client.edit_message(
                            peer, message_id, text, formatting_entities=entities, link_preview=False
                        )
                    except MessageNotModifiedError:
                        # Same text, different entities: Telegram may call it a no-op.
                        # A zero-width tweak forces the update, then restore.
                        await self.client.edit_message(peer, message_id, text + "⁠",
                                                       formatting_entities=entities, link_preview=False)
                        await self.client.edit_message(peer, message_id, text,
                                                       formatting_entities=entities, link_preview=False)
                    return True
                except Exception as e:
                    if attempt == 1 and self.client and not self.client.is_connected():
                        log.info("Styler disconnected, reconnecting")
                        continue
                    log.warning("Styler could not restyle post %s in %s: %s", message_id, chat_id, e)
                    return False
        return False

    async def stop(self) -> None:
        if self.client:
            await self.client.disconnect()
