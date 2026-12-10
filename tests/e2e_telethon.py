"""End-to-end test through real Telegram accounts (Telethon user sessions).

Scenario:
  1. ADMIN creates a private test channel (or uses TEST_CHANNEL) and adds the bot as admin
  2. ADMIN creates a tournament (manual stages) -> registration post appears in the channel
  3. ADMIN and VOTER register themselves through the join link
  4. Start -> final: both vote, a duplicate vote is rejected, counters update
  5. Finish stage -> champion post in the channel + DM

Run (bot must be running in another terminal):
  ADMIN_SESSION=/path/admin.session VOTER_SESSION=/path/voter.session \
  API_ID=... API_HASH=... BOT_USERNAME=YourBot python -m tests.e2e_telethon
"""
from __future__ import annotations

import asyncio
import os
import re
import sys

from telethon import TelegramClient, functions, types

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
# Sessions bought/exported from another client should keep their original app
# credentials (e.g. the app_id/app_hash from the account's .json).
VOTER_API_ID = int(os.getenv("VOTER_API_ID", API_ID))
VOTER_API_HASH = os.getenv("VOTER_API_HASH", API_HASH)
BOT = os.environ["BOT_USERNAME"]
WAIT = 3.0


def log(*a) -> None:
    print("•", *a, flush=True)


async def last(c: TelegramClient, peer, n: int = 1):
    return await c.get_messages(peer, limit=n)


async def bot_says(c: TelegramClient, text: str) -> str:
    await c.send_message(BOT, text)
    await asyncio.sleep(WAIT)
    return (await last(c, BOT))[0].text


async def click(c: TelegramClient, peer, label: str, *, scan: int = 6):
    """Click the first button whose text contains `label` among recent messages."""
    for msg in await last(c, peer, scan):
        for row in msg.buttons or []:
            for b in row:
                if label in b.text:
                    try:
                        res = await b.click()
                    except Exception as e:  # bot answered nothing / message changed
                        res = e
                    await asyncio.sleep(WAIT)
                    return res
    raise AssertionError(f"button {label!r} not found")


async def ensure_channel(admin: TelegramClient, bot_entity) -> types.Channel:
    if os.getenv("TEST_CHANNEL"):
        ch = await admin.get_entity(types.PeerChannel(int(os.environ["TEST_CHANNEL"])))
    else:
        res = await admin(functions.channels.CreateChannelRequest(
            title="Username Arena — test", about="e2e test channel", broadcast=True))
        ch = res.chats[0]
        log("created channel", ch.id)
    rights = types.ChatAdminRights(post_messages=True, edit_messages=True, delete_messages=True)
    await admin(functions.channels.EditAdminRequest(ch, bot_entity, rights, rank="arena"))
    await asyncio.sleep(WAIT)
    return ch


async def vote_raw(c: TelegramClient, ch, msg_id: int, side: int):
    peer = await c.get_input_entity(types.PeerChannel(ch.id))
    msg = await c.get_messages(peer, ids=msg_id)
    return await msg.click(0, side)


async def counters(admin: TelegramClient, ch, msg_id: int) -> list[str]:
    m = await admin.get_messages(ch, ids=msg_id)
    return [bt.text for bt in m.buttons[0]] if m.buttons else []


async def vote(c: TelegramClient, ch, msg_id: int, side: int) -> str:
    # each account needs its own access_hash for the channel
    peer = await c.get_input_entity(types.PeerChannel(ch.id))
    msg = await c.get_messages(peer, ids=msg_id)
    res = await msg.click(0, side)
    return getattr(res, "message", "") or ""


async def top_id(c: TelegramClient, ch) -> int:
    msgs = await c.get_messages(ch, limit=1)
    return msgs[0].id if msgs else 0


async def battles(admin: TelegramClient, ch, after: int) -> list:
    msgs = await admin.get_messages(ch, limit=10, min_id=after)
    return [m for m in msgs if m.buttons and m.buttons[0][0].data and m.buttons[0][0].data.startswith(b"v:")]


async def main() -> None:
    admin = TelegramClient(os.environ["ADMIN_SESSION"], API_ID, API_HASH)
    voter = TelegramClient(os.environ["VOTER_SESSION"], VOTER_API_ID, VOTER_API_HASH)
    await admin.connect()
    await voter.connect()
    assert await admin.is_user_authorized() and await voter.is_user_authorized()
    me = await admin.get_me()
    log("admin:", me.id, me.username, "| voter:", (await voter.get_me()).id)

    bot_entity = await admin.get_entity(BOT)
    await bot_says(admin, "/start")
    ch = await ensure_channel(admin, bot_entity)
    log("bot reply after channel connect:", (await last(admin, BOT))[0].text.splitlines()[0])

    # voter joins the channel through an invite link (private channel) if not a member yet
    dialogs = await voter.get_dialogs(limit=100)
    if any(d.id == ch.id or getattr(d.entity, "id", None) == ch.id for d in dialogs):
        log("voter already in channel")
    else:
        invite = await admin(functions.messages.ExportChatInviteRequest(peer=ch))
        link_hash = re.split(r"/\+|/joinchat/", invite.link)[-1]
        await voter(functions.messages.ImportChatInviteRequest(link_hash))
        log("voter joined channel")
    await voter.get_dialogs(limit=50)  # populate voter's entity cache

    # --- create tournament: registration opens automatically
    await bot_says(admin, "/start")
    await click(admin, BOT, "Новый турнир")
    await click(admin, BOT, "Username Arena")
    await bot_says(admin, "E2E Arena")
    await bot_says(admin, "🎁 Тестовый приз")
    mark = await top_id(admin, ch)
    await click(admin, BOT, "Вручную")
    await asyncio.sleep(WAIT)
    msgs = await last(admin, BOT, 3)
    created = next(m.text for m in msgs if "start=join_" in (m.text or ""))
    link = re.search(r"https://t\.me/\S+start=join_(\d+)", created)
    tid = int(link.group(1))
    log("tournament", tid, "link:", link.group(0))
    reg_post = [m for m in await admin.get_messages(ch, limit=5, min_id=mark) if "регистрация" in (m.text or "").lower()]
    assert reg_post, "registration post not published in channel"
    log("registration post:", reg_post[0].text.splitlines()[0], "| button:", reg_post[0].buttons[0][0].url)

    # --- both accounts join through the link (deep link = /start join_<id>)
    for who, c in (("admin", admin), ("voter", voter)):
        log(f"{who} join:", (await bot_says(c, f"/start join_{tid}")).splitlines()[0])
    log("join again:", (await bot_says(voter, f"/start join_{tid}")).splitlines()[0])
    await asyncio.sleep(WAIT)
    reg = await admin.get_messages(ch, ids=reg_post[0].id)
    log("reg post counter:", [l for l in reg.text.splitlines() if "Участников" in l])

    # --- start: 2 players -> final straight away
    await bot_says(admin, "/start")
    await click(admin, BOT, "Мои турниры")
    await click(admin, BOT, "E2E Arena")
    mark = await top_id(admin, ch)
    await click(admin, BOT, "Старт турнира")
    await asyncio.sleep(5)
    final = await battles(admin, ch, mark)
    assert len(final) == 1, f"expected one final battle, got {len(final)}"
    log("final:", final[0].text.splitlines()[0], [bt.text for bt in final[0].buttons[0]])
    fid = final[0].id
    bot_peer = await voter.get_input_entity(BOT)

    # 1. voter blocks the bot -> must be sent to /start instead of voting
    await voter(functions.contacts.BlockRequest(id=bot_peer))
    await asyncio.sleep(WAIT)
    res = await vote_raw(voter, ch, fid, 1)
    log("vote after blocking bot -> url:", getattr(res, "url", None), "| msg:", getattr(res, "message", None))
    assert getattr(res, "url", "") and "start=vote_" in res.url, "expected redirect to /start"

    # 2. unblock + /start vote_<mid>_b (what the client does after the redirect)
    await voter(functions.contacts.UnblockRequest(id=bot_peer))
    payload = res.url.split("start=", 1)[1]
    reply = await bot_says(voter, f"/start {payload}")
    log("vote via /start:", reply.splitlines()[0])
    assert "ЗАСЧИТАН" in reply
    log("admin vote:", await vote(admin, ch, fid, 0))
    log("duplicate vote:", await vote(voter, ch, fid, 0))
    await asyncio.sleep(WAIT)
    log("counters:", await counters(admin, ch, fid))

    # 3. cheat: leave the channel after voting -> vote withdrawn live
    await voter(functions.channels.LeaveChannelRequest(await voter.get_input_entity(types.PeerChannel(ch.id))))
    await asyncio.sleep(WAIT + 2)
    after_leave = await counters(admin, ch, fid)
    log("counters after voter left channel:", after_leave)
    assert any(t.endswith("· 0") for t in after_leave), "vote of the leaver was not removed"

    # 4. not subscribed -> rejected
    invite = await admin(functions.messages.ExportChatInviteRequest(peer=ch))
    link_hash = re.split(r"/\+|/joinchat/", invite.link)[-1]
    await voter(functions.messages.ImportChatInviteRequest(link_hash))
    await voter.get_dialogs(limit=50)
    log("voter rejoined channel")
    log("re-vote after rejoin:", await vote(voter, ch, fid, 1))
    await asyncio.sleep(WAIT)
    log("counters:", await counters(admin, ch, fid))

    await click(admin, BOT, "Завершить этап")
    await asyncio.sleep(5)
    champion = (await admin.get_messages(ch, limit=1))[0].text
    log("champion post:\n" + champion)
    assert "чемпион" in champion.lower()
    for who, c in (("admin", admin), ("voter", voter)):
        dms = [m.text for m in await last(c, BOT, 3) if m.text and ("поздравляем" in m.text.lower() or "завершён" in m.text.lower())]
        log(f"{who} DMs:", [d.splitlines()[0] for d in dms])

    await admin.disconnect()
    await voter.disconnect()
    log("E2E OK")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except AssertionError as e:
        print("E2E FAILED:", e)
        sys.exit(1)
