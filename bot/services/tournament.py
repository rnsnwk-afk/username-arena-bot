"""Tournament engine: registration, stages, voting, finals."""
from __future__ import annotations

import asyncio
import logging
import random
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from aiogram import Bot
from aiogram.enums import ChatMemberStatus

from bot import keyboards as kb
from bot import texts
from bot.config import Config
from bot.db import Database, now
from bot.services.bracket import decide, make_pairs, stage_title
from bot.services.styler import Styler
from bot.services.tg import tg_call

log = logging.getLogger(__name__)

POST_DELAY = 1.1  # seconds between posts to one channel (flood control)
REVALIDATE_CONCURRENCY = 8  # parallel getChatMember calls when counting votes
MEMBER_STATUSES = {
    ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.MEMBER, ChatMemberStatus.RESTRICTED,
}


@dataclass(frozen=True)
class VoteResult:
    text: str
    ok: bool = False
    need_start: bool = False  # the user must open the bot and press /start first


class TournamentService:
    def __init__(
        self, bot: Bot, db: Database, cfg: Config, bot_username: str, styler: Styler | None = None
    ) -> None:
        self.bot = bot
        self.styler = styler
        self.db = db
        self.cfg = cfg
        self.bot_username = bot_username
        self.rng = random.SystemRandom()
        # One lock per tournament: stage transitions are serialized, unrelated
        # tournaments are not.
        self._locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._refresh: dict[str, asyncio.Task] = {}
        self._last_click: dict[int, float] = {}

    # ---- helpers ------------------------------------------------------------
    def fmt_time(self, ts: int | None) -> str | None:
        if ts is None:
            return None
        return datetime.fromtimestamp(ts, self.cfg.tz).strftime("%d.%m %H:%M")

    async def membership(self, channel_id: int, user_id: int) -> bool | None:
        """True/False if Telegram answered, None if the check itself failed
        (so a flaky API never silently deletes an honest vote)."""
        member = await tg_call(lambda: self.bot.get_chat_member(channel_id, user_id), "get_chat_member")
        if member is None:
            return None
        return member.status in MEMBER_STATUSES

    async def is_channel_member(self, channel_id: int, user_id: int) -> bool:
        return bool(await self.membership(channel_id, user_id))

    # ---- channel posting (bot posts, styler adds premium emoji) -------------
    async def _post(self, t, html: str, what: str, markup=None):
        msg = await tg_call(
            lambda: self.bot.send_message(t["channel_id"], html, reply_markup=markup), what
        )
        if msg and self.styler:
            await self.styler.restyle(t["channel_id"], msg.message_id, html)
        return msg

    async def _edit(self, t, message_id: int, html: str, what: str, markup=None):
        res = await tg_call(
            lambda: self.bot.edit_message_text(
                html, chat_id=t["channel_id"], message_id=message_id, reply_markup=markup
            ),
            what,
        )
        if res and self.styler:
            await self.styler.restyle(t["channel_id"], message_id, html)
        return res

    def start_vote_link(self, mid: int, side: str) -> str:
        return f"https://t.me/{self.bot_username}?start=vote_{mid}_{side}"

    @staticmethod
    def post_link(t, message_id: int | None) -> str | None:
        if not message_id:
            return None
        if t["channel_username"]:
            return f"https://t.me/{t['channel_username']}/{message_id}"
        return f"https://t.me/c/{str(t['channel_id']).removeprefix('-100')}/{message_id}"

    async def is_channel_admin(self, channel_id: int, user_id: int) -> bool:
        member = await tg_call(lambda: self.bot.get_chat_member(channel_id, user_id), "get_chat_member")
        return member is not None and member.status in (ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR)

    def _debounced(self, key: str, coro_factory) -> None:
        """Run coro_factory() once after the refresh delay, coalescing bursts
        (many votes in a second -> one message edit)."""
        task = self._refresh.get(key)
        if task and not task.done():
            return

        async def runner() -> None:
            await asyncio.sleep(self.cfg.vote_refresh_delay)
            # Drop the key *before* reading state: a vote arriving while we
            # edit schedules a fresh refresh instead of being lost.
            self._refresh.pop(key, None)
            try:
                await coro_factory()
            except Exception:
                log.exception("Refresh %s failed", key)

        self._refresh[key] = asyncio.create_task(runner())

    # ---- registration -------------------------------------------------------
    def join_link(self, tid: int) -> str:
        return f"https://t.me/{self.bot_username}?start=join_{tid}"

    async def open_registration(self, tid: int) -> str | None:
        if not await self.db.set_status(tid, "registration", expected=("draft",)):
            return "Регистрацию можно открыть только у черновика."
        t = await self.db.get_tournament(tid)
        names = [p["username"] for p in await self.db.participants(tid)]
        msg = await self._post(
            t, texts.registration_post(t, names, True), "post registration", kb.join(self.bot_username, tid)
        )
        if msg is None:
            await self.db.set_status(tid, "draft", expected=("registration",))
            return "Не удалось опубликовать пост в канале. Проверь права бота."
        await self.db.set_reg_message(tid, msg.message_id)
        return None

    def refresh_registration(self, tid: int) -> None:
        self._debounced(f"reg:{tid}", lambda: self._edit_registration(tid))

    async def _edit_registration(self, tid: int, *, force_closed: bool = False) -> None:
        t = await self.db.get_tournament(tid)
        if not t or not t["reg_message_id"]:
            return
        open_ = t["status"] == "registration" and not force_closed
        names = [p["username"] for p in await self.db.participants(tid)]
        await self._edit(
            t, t["reg_message_id"], texts.registration_post(t, names, open_), "edit registration",
            kb.join(self.bot_username, tid) if open_ else None,
        )

    async def join(self, tid: int, user_id: int, username: str | None) -> str:
        t = await self.db.get_tournament(tid)
        if not t:
            return texts.NOT_FOUND
        if t["status"] != "registration":
            return texts.join_fail(texts.JOIN_CLOSED)
        if not username:
            return texts.join_fail(texts.JOIN_NO_USERNAME)
        mine = await self.db.participant_by_user(tid, user_id)
        if mine:
            return texts.join_already(mine["username"])
        if self.cfg.require_subscription and not await self.is_channel_member(t["channel_id"], user_id):
            return texts.join_fail(texts.JOIN_NOT_SUBSCRIBED)
        if await self.db.count_participants(tid) >= self.cfg.max_participants:
            return texts.join_fail(texts.JOIN_FULL)
        existing = await self.db.get_participant(tid, username)
        if existing:
            if await self.db.claim_participant(tid, username, user_id):
                self.refresh_registration(tid)
                return texts.join_ok(t, username)
            return texts.join_fail(texts.JOIN_TAKEN)
        if not await self.db.add_participant(tid, username, user_id):
            return texts.join_fail(texts.JOIN_TAKEN)
        self.refresh_registration(tid)
        return texts.join_ok(t, username)

    # ---- stages -------------------------------------------------------------
    async def start(self, tid: int) -> str | None:
        async with self._locks[tid]:
            players = [p["username"] for p in await self.db.participants(tid)]
            if len(players) < 2:
                return "Нужно минимум 2 участника."
            if not await self.db.set_status(tid, "running", expected=("draft", "registration")):
                return "Турнир уже запущен или закрыт."
            await self._edit_registration(tid, force_closed=True)
            await self.db.set_stage(tid, 1)
            await self._launch_stage(tid, 1, players, shuffle=True)
            return None

    async def _launch_stage(self, tid: int, stage: int, players: list[str], *, shuffle: bool) -> None:
        t = await self.db.get_tournament(tid)
        title = stage_title(len(players), stage)
        ends_at = now() + t["stage_minutes"] * 60 if t["stage_minutes"] else None
        until = self.fmt_time(ends_at)
        pairs = make_pairs(players, shuffle=shuffle, rng=self.rng)
        fights = [(a, b) for a, b in pairs if b is not None]
        byes = [a for a, b in pairs if b is None]

        await self._post(t, texts.stage_header(t, title, len(fights), byes, until), "post stage header")
        failed, fight_no = 0, 0
        for num, (a, b) in enumerate(pairs, 1):
            mid = await self.db.create_match(tid, stage, num, a, b, ends_at)
            if b is None:
                continue
            fight_no += 1
            await asyncio.sleep(POST_DELAY)
            msg = await self._post(
                t, texts.match_post(t, title, fight_no, len(fights), a, b, until), f"post match {mid}",
                kb.vote(mid, a, b, 0, 0),
            )
            if msg is None:
                failed += 1
            else:
                await self.db.set_match_message(mid, msg.message_id)
        if failed:
            await self._notify_owner(t, texts.owner_post_failed(failed))

    async def finish_stage(self, tid: int, stage: int | None = None) -> str | None:
        """Finish `stage` (default: the stage that is current *before* waiting
        for the lock). Pinning the stage means a timer firing together with the
        admin button can't close the freshly launched next stage too."""
        if stage is None:
            t = await self.db.get_tournament(tid)
            if not t:
                return texts.NOT_FOUND
            stage = t["stage"]
        async with self._locks[tid]:
            t = await self.db.get_tournament(tid)
            if not t or t["status"] != "running":
                return "Турнир сейчас не идёт."
            if t["stage"] != stage:
                return "Этап уже завершён."
            if await self.db.close_stage(tid, stage) == 0 and not await self._stage_needs_resolve(tid, stage):
                return "Этап уже завершён."

            matches = await self.db.stage_matches(tid, stage)
            players_left = sum(2 if m["b"] else 1 for m in matches)
            title = stage_title(players_left, stage)
            winners: list[str] = []
            runner_up: str | None = None
            for m in matches:
                if m["b"] is None:
                    winners.append(m["a"])
                    continue
                if not m["winner"]:
                    await self._revalidate(t, m["id"])
                va, vb = await self.db.vote_counts(m["id"])
                removed = (await self.db.get_match(m["id"]))["removed_votes"]
                if m["winner"]:  # already resolved before a crash/restart
                    winner, lot = m["winner"], bool(m["tie_break"])
                else:
                    winner, lot = decide(m["a"], m["b"], va, vb, self.rng)
                    await self.db.set_match_winner(m["id"], winner, lot)
                loser = m["b"] if winner == m["a"] else m["a"]
                runner_up = loser
                await self.db.eliminate(tid, loser, stage)
                winners.append(winner)
                if m["message_id"]:
                    await self._edit(
                        t, m["message_id"],
                        texts.match_result(t, title, m["num"], m["a"], m["b"], va, vb, winner, lot, removed),
                        f"edit result {m['id']}",
                    )
                    await asyncio.sleep(0.3)

            if len(winners) == 1:
                await self._crown(t, winners[0], runner_up if players_left == 2 else None)
                return None

            next_stage = stage + 1
            await asyncio.sleep(POST_DELAY)
            await self._post(
                t, texts.stage_summary(t, title, winners, stage_title(len(winners), next_stage)), "post stage summary"
            )
            await self.db.set_stage(tid, next_stage)
            await asyncio.sleep(POST_DELAY)
            # Keep bracket order after stage 1, so the grid is deterministic.
            await self._launch_stage(tid, next_stage, winners, shuffle=False)
            return None

    async def _stage_needs_resolve(self, tid: int, stage: int) -> bool:
        """True if the stage was closed but the bot died before resolving it."""
        return any(m["b"] and not m["winner"] for m in await self.db.stage_matches(tid, stage))

    async def _crown(self, t, winner: str, runner_up: str | None) -> None:
        if not await self.db.finish_tournament(t["id"], winner):
            return
        t = await self.db.get_tournament(t["id"])
        await asyncio.sleep(POST_DELAY)
        await self._post(t, texts.champion_post(t, winner, runner_up), "post champion")
        p = await self.db.get_participant(t["id"], winner)
        if p and p["user_id"]:
            await tg_call(lambda: self.bot.send_message(p["user_id"], texts.winner_dm(t)), "dm winner")
        await self._notify_owner(t, texts.owner_finished(t, winner))

    async def cancel(self, tid: int) -> str | None:
        async with self._locks[tid]:
            t = await self.db.get_tournament(tid)
            if not t:
                return texts.NOT_FOUND
            if not await self.db.set_status(tid, "cancelled", expected=("draft", "registration", "running")):
                return "Турнир уже завершён."
            if t["status"] == "registration":
                await self._edit_registration(tid)
            if t["status"] == "running":
                await self.db.close_stage(tid, t["stage"])
                matches = await self.db.stage_matches(tid, t["stage"])
                title = stage_title(sum(2 if m["b"] else 1 for m in matches), t["stage"])
                for m in matches:
                    if m["b"] and m["message_id"]:
                        await self._edit(
                            t, m["message_id"], texts.cancelled_match(t, title, m["num"], m["a"], m["b"]),
                            "edit cancelled match",
                        )
            return None

    async def _notify_owner(self, t, text: str) -> None:
        await tg_call(lambda: self.bot.send_message(t["owner_id"], text), "notify owner")

    # ---- voting & anti-fraud ------------------------------------------------
    def _throttled(self, user_id: int) -> bool:
        t = time.monotonic()
        last = self._last_click.get(user_id, 0.0)
        self._last_click[user_id] = t
        if len(self._last_click) > 50_000:  # keep memory bounded
            self._last_click.clear()
        return t - last < self.cfg.vote_cooldown

    async def vote(self, mid: int, user_id: int, side: str, *, from_start: bool = False) -> VoteResult:
        """All anti-fraud rules live here, in order of cost (cheap first):
        match is open -> click throttle -> user pressed /start -> subscribed
        -> minimum subscription age -> one vote per user (DB primary key)."""
        m = await self.db.get_match(mid)
        if not m or m["status"] != "open" or m["b"] is None:
            return VoteResult("Голосование по этой битве закрыто.")
        if m["ends_at"] and now() >= m["ends_at"]:
            return VoteResult("Время голосования вышло ⏳")
        t = await self.db.get_tournament(m["tournament_id"])
        if t["status"] != "running" or m["stage"] != t["stage"]:
            return VoteResult("Голосование по этой битве закрыто.")
        if not from_start and self._throttled(user_id):
            return VoteResult("Не так быстро 🙂 Попробуй через секунду.")
        if not await self.db.is_started(user_id):
            return VoteResult("Сначала запусти бота", need_start=True)
        prev = await self.db.user_vote(mid, user_id)
        if prev:
            return VoteResult(f"Ты уже голосовал за {texts.at(m[prev])} в этой битве. Голос изменить нельзя.")
        if self.cfg.require_subscription:
            member = await self.membership(t["channel_id"], user_id)
            if member is None:
                return VoteResult("Не удалось проверить подписку. Попробуй ещё раз.")
            if not member:
                return VoteResult("Голосовать могут только подписчики канала. Подпишись и нажми снова.")
        if self.cfg.min_sub_minutes:
            joined = await self.db.joined_at(t["channel_id"], user_id)
            if joined and now() - joined < self.cfg.min_sub_minutes * 60:
                left = self.cfg.min_sub_minutes - (now() - joined) // 60
                return VoteResult(f"Ты подписался совсем недавно. Голосовать можно через {left} мин.")
        if not await self.db.add_vote(mid, user_id, side):
            return VoteResult("Ты уже голосовал в этой битве.")
        log.info("vote match=%s user=%s side=%s", mid, user_id, side)
        self._debounced(f"m:{mid}", lambda: self._refresh_match(mid))
        return VoteResult(f"✅ Голос за {texts.at(m[side])} принят!", ok=True)

    async def vote_via_start(self, mid: int, side: str, user_id: int) -> tuple[str, str | None]:
        """Vote that arrived through t.me/bot?start=vote_… after the user was
        sent to the bot. Returns (HTML reply, link back to the battle)."""
        res = await self.vote(mid, user_id, side, from_start=True)
        m = await self.db.get_match(mid)
        t = await self.db.get_tournament(m["tournament_id"]) if m else None
        back = self.post_link(t, m["message_id"]) if m and t else None
        if res.ok and m and t:
            return texts.vote_counted(t, m[side], m["a"] if side == "b" else m["b"]), back
        return texts.vote_failed(res.text), back

    async def on_left_channel(self, channel_id: int, user_id: int) -> None:
        """Subscribe -> vote -> unsubscribe is the classic cheat: votes of users
        who leave the channel are withdrawn from every open battle there."""
        await self.db.record_leave(channel_id, user_id)
        mids = await self.db.remove_user_open_votes(user_id, channel_id)
        if mids:
            log.info("user %s left channel %s: removed votes in matches %s", user_id, channel_id, mids)
        for mid in mids:
            self._debounced(f"m:{mid}", lambda mid=mid: self._refresh_match(mid))

    async def on_bot_blocked(self, user_id: int) -> None:
        await self.db.set_user_active(user_id, False)
        mids = await self.db.remove_user_open_votes(user_id)
        if mids:
            log.info("user %s blocked the bot: removed votes in matches %s", user_id, mids)
        for mid in mids:
            self._debounced(f"m:{mid}", lambda mid=mid: self._refresh_match(mid))

    async def _revalidate(self, t, mid: int) -> None:
        """Final audit before counting: drop votes of users who are no longer
        subscribed or have blocked the bot (covers updates missed while the
        bot was offline)."""
        voters = await self.db.match_voters(mid)
        sem = asyncio.Semaphore(REVALIDATE_CONCURRENCY)

        async def is_bad(row) -> int | None:
            if not row["started"]:
                return row["user_id"]
            if not self.cfg.require_subscription:
                return None
            async with sem:
                member = await self.membership(t["channel_id"], row["user_id"])
            return row["user_id"] if member is False else None

        bad = [u for u in await asyncio.gather(*(is_bad(r) for r in voters)) if u]
        if bad:
            removed = await self.db.remove_votes(mid, bad)
            log.info("revalidate match=%s: removed %s votes", mid, removed)

    async def _refresh_match(self, mid: int) -> None:
        m = await self.db.get_match(mid)
        if not m or m["status"] != "open" or not m["message_id"]:
            return
        t = await self.db.get_tournament(m["tournament_id"])
        va, vb = await self.db.vote_counts(mid)
        await tg_call(
            lambda: self.bot.edit_message_reply_markup(
                chat_id=t["channel_id"], message_id=m["message_id"],
                reply_markup=kb.vote(mid, m["a"], m["b"], va, vb),
            ),
            f"refresh match {mid}",
        )

    # ---- timer --------------------------------------------------------------
    async def run_timer(self, interval: float = 10.0) -> None:
        log.info("Stage timer started")
        while True:
            try:
                for tid, stage in await self.db.due_tournaments(now()):
                    log.info("Stage timer: finishing stage %s of tournament %s", stage, tid)
                    await self.finish_stage(tid, stage)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Stage timer iteration failed")
            await asyncio.sleep(interval)
