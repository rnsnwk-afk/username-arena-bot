"""SQLite storage. All state-changing operations are atomic conditional
UPDATE/INSERT statements, so concurrent handlers (votes, the stage timer,
admin buttons) cannot double-apply the same transition."""
from __future__ import annotations

import time
from typing import Any

import aiosqlite

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS channels(
    chat_id   INTEGER PRIMARY KEY,
    title     TEXT NOT NULL,
    username  TEXT,
    owner_id  INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1,
    added_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS tournaments(
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id       INTEGER NOT NULL,
    channel_id     INTEGER NOT NULL REFERENCES channels(chat_id),
    title          TEXT NOT NULL,
    prize          TEXT,
    stage_minutes  INTEGER NOT NULL DEFAULT 0,
    status         TEXT NOT NULL DEFAULT 'draft',
    stage          INTEGER NOT NULL DEFAULT 0,
    reg_message_id INTEGER,
    winner         TEXT,
    created_at     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS participants(
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id),
    username      TEXT NOT NULL COLLATE NOCASE,
    user_id       INTEGER,
    out_stage     INTEGER,
    joined_at     INTEGER NOT NULL,
    PRIMARY KEY(tournament_id, username)
);

CREATE TABLE IF NOT EXISTS matches(
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id),
    stage         INTEGER NOT NULL,
    num           INTEGER NOT NULL,
    a             TEXT NOT NULL,
    b             TEXT,
    message_id    INTEGER,
    status        TEXT NOT NULL DEFAULT 'open',
    winner        TEXT,
    tie_break     INTEGER NOT NULL DEFAULT 0,
    ends_at       INTEGER
);
CREATE INDEX IF NOT EXISTS ix_matches_ts ON matches(tournament_id, stage);
CREATE INDEX IF NOT EXISTS ix_matches_open ON matches(status, ends_at);

-- Anyone who pressed /start in the bot. active=0 after the user blocks it.
CREATE TABLE IF NOT EXISTS users(
    user_id    INTEGER PRIMARY KEY,
    username   TEXT,
    first_name TEXT,
    active     INTEGER NOT NULL DEFAULT 1,
    started_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

-- Channel joins/leaves seen via chat_member updates (anti-fraud).
CREATE TABLE IF NOT EXISTS channel_members(
    chat_id   INTEGER NOT NULL,
    user_id   INTEGER NOT NULL,
    joined_at INTEGER,
    left_at   INTEGER,
    PRIMARY KEY(chat_id, user_id)
);

CREATE TABLE IF NOT EXISTS votes(
    match_id INTEGER NOT NULL REFERENCES matches(id),
    user_id  INTEGER NOT NULL,
    side     TEXT NOT NULL CHECK(side IN ('a', 'b')),
    voted_at INTEGER NOT NULL,
    PRIMARY KEY(match_id, user_id)
);
"""

Row = aiosqlite.Row


def now() -> int:
    return int(time.time())


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self._conn: aiosqlite.Connection | None = None

    @property
    def conn(self) -> aiosqlite.Connection:
        assert self._conn is not None, "Database.connect() was not called"
        return self._conn

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.executescript(SCHEMA)
        await self._migrate()
        await self._conn.commit()

    async def _migrate(self) -> None:
        """Additive column migrations for databases created by older versions."""
        async with self.conn.execute("PRAGMA table_info(matches)") as cur:
            cols = {r["name"] for r in await cur.fetchall()}
        if "removed_votes" not in cols:
            await self.conn.execute("ALTER TABLE matches ADD COLUMN removed_votes INTEGER NOT NULL DEFAULT 0")

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def _one(self, sql: str, *args: Any) -> Row | None:
        async with self.conn.execute(sql, args) as cur:
            return await cur.fetchone()

    async def _all(self, sql: str, *args: Any) -> list[Row]:
        async with self.conn.execute(sql, args) as cur:
            return list(await cur.fetchall())

    async def _write(self, sql: str, *args: Any) -> int:
        """Execute and commit; returns affected row count."""
        cur = await self.conn.execute(sql, args)
        await self.conn.commit()
        return cur.rowcount

    # ---- channels ---------------------------------------------------------
    async def upsert_channel(self, chat_id: int, title: str, username: str | None, owner_id: int) -> None:
        await self._write(
            "INSERT INTO channels(chat_id, title, username, owner_id, active, added_at) "
            "VALUES(?, ?, ?, ?, 1, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title, username=excluded.username, "
            "owner_id=excluded.owner_id, active=1",
            chat_id, title, username, owner_id, now(),
        )

    async def deactivate_channel(self, chat_id: int) -> None:
        await self._write("UPDATE channels SET active=0 WHERE chat_id=?", chat_id)

    async def get_channel(self, chat_id: int) -> Row | None:
        return await self._one("SELECT * FROM channels WHERE chat_id=?", chat_id)

    async def user_channels(self, owner_id: int) -> list[Row]:
        return await self._all(
            "SELECT * FROM channels WHERE owner_id=? AND active=1 ORDER BY added_at DESC", owner_id
        )

    # ---- tournaments ------------------------------------------------------
    async def create_tournament(
        self, owner_id: int, channel_id: int, title: str, prize: str | None, stage_minutes: int
    ) -> int:
        cur = await self.conn.execute(
            "INSERT INTO tournaments(owner_id, channel_id, title, prize, stage_minutes, created_at) "
            "VALUES(?, ?, ?, ?, ?, ?)",
            (owner_id, channel_id, title, prize, stage_minutes, now()),
        )
        await self.conn.commit()
        return int(cur.lastrowid)

    async def get_tournament(self, tid: int) -> Row | None:
        return await self._one(
            "SELECT t.*, c.title AS channel_title, c.username AS channel_username "
            "FROM tournaments t JOIN channels c ON c.chat_id = t.channel_id WHERE t.id=?",
            tid,
        )

    async def user_tournaments(self, owner_id: int, limit: int = 20) -> list[Row]:
        return await self._all(
            "SELECT * FROM tournaments WHERE owner_id=? ORDER BY id DESC LIMIT ?", owner_id, limit
        )

    async def set_status(self, tid: int, new: str, *, expected: tuple[str, ...]) -> bool:
        """Atomic status transition; False if the tournament was not in `expected`."""
        marks = ",".join("?" * len(expected))
        n = await self._write(
            f"UPDATE tournaments SET status=? WHERE id=? AND status IN ({marks})", new, tid, *expected
        )
        return n == 1

    async def set_reg_message(self, tid: int, message_id: int) -> None:
        await self._write("UPDATE tournaments SET reg_message_id=? WHERE id=?", message_id, tid)

    async def set_stage(self, tid: int, stage: int) -> None:
        await self._write("UPDATE tournaments SET stage=? WHERE id=?", stage, tid)

    async def finish_tournament(self, tid: int, winner: str) -> bool:
        n = await self._write(
            "UPDATE tournaments SET status='finished', winner=? WHERE id=? AND status='running'",
            winner, tid,
        )
        return n == 1

    # ---- participants -----------------------------------------------------
    async def participants(self, tid: int, *, alive_only: bool = False) -> list[Row]:
        sql = "SELECT * FROM participants WHERE tournament_id=?"
        if alive_only:
            sql += " AND out_stage IS NULL"
        return await self._all(sql + " ORDER BY joined_at, username", tid)

    async def count_participants(self, tid: int) -> int:
        row = await self._one("SELECT COUNT(*) AS n FROM participants WHERE tournament_id=?", tid)
        return int(row["n"]) if row else 0

    async def get_participant(self, tid: int, username: str) -> Row | None:
        return await self._one(
            "SELECT * FROM participants WHERE tournament_id=? AND username=?", tid, username
        )

    async def participant_by_user(self, tid: int, user_id: int) -> Row | None:
        return await self._one(
            "SELECT * FROM participants WHERE tournament_id=? AND user_id=?", tid, user_id
        )

    async def add_participant(self, tid: int, username: str, user_id: int | None) -> bool:
        n = await self._write(
            "INSERT OR IGNORE INTO participants(tournament_id, username, user_id, joined_at) "
            "VALUES(?, ?, ?, ?)",
            tid, username, user_id, now(),
        )
        return n == 1

    async def claim_participant(self, tid: int, username: str, user_id: int) -> bool:
        """Attach a Telegram user to a username the admin added manually."""
        n = await self._write(
            "UPDATE participants SET user_id=? WHERE tournament_id=? AND username=? AND user_id IS NULL",
            user_id, tid, username,
        )
        return n == 1

    async def eliminate(self, tid: int, username: str, stage: int) -> None:
        await self._write(
            "UPDATE participants SET out_stage=? WHERE tournament_id=? AND username=? AND out_stage IS NULL",
            stage, tid, username,
        )

    # ---- matches ----------------------------------------------------------
    async def create_match(
        self, tid: int, stage: int, num: int, a: str, b: str | None, ends_at: int | None
    ) -> int:
        status, winner = ("closed", a) if b is None else ("open", None)
        cur = await self.conn.execute(
            "INSERT INTO matches(tournament_id, stage, num, a, b, status, winner, ends_at) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
            (tid, stage, num, a, b, status, winner, ends_at),
        )
        await self.conn.commit()
        return int(cur.lastrowid)

    async def set_match_message(self, mid: int, message_id: int) -> None:
        await self._write("UPDATE matches SET message_id=? WHERE id=?", message_id, mid)

    async def get_match(self, mid: int) -> Row | None:
        return await self._one("SELECT * FROM matches WHERE id=?", mid)

    async def stage_matches(self, tid: int, stage: int) -> list[Row]:
        return await self._all(
            "SELECT * FROM matches WHERE tournament_id=? AND stage=? ORDER BY num", tid, stage
        )

    async def close_stage(self, tid: int, stage: int) -> int:
        """Close every open match of the stage. Returns how many were closed;
        0 means another coroutine already closed this stage."""
        return await self._write(
            "UPDATE matches SET status='closed' WHERE tournament_id=? AND stage=? AND status='open'",
            tid, stage,
        )

    async def set_match_winner(self, mid: int, winner: str, tie_break: bool) -> None:
        await self._write(
            "UPDATE matches SET winner=?, tie_break=? WHERE id=?", winner, int(tie_break), mid
        )

    async def due_tournaments(self, ts: int) -> list[tuple[int, int]]:
        rows = await self._all(
            "SELECT DISTINCT m.tournament_id AS tid, m.stage AS stage FROM matches m "
            "JOIN tournaments t ON t.id = m.tournament_id "
            "WHERE m.status='open' AND m.ends_at IS NOT NULL AND m.ends_at<=? "
            "AND t.status='running' AND m.stage = t.stage",
            ts,
        )
        return [(int(r["tid"]), int(r["stage"])) for r in rows]

    # ---- users -------------------------------------------------------------
    async def upsert_user(self, user_id: int, username: str | None, first_name: str | None) -> None:
        ts = now()
        await self._write(
            "INSERT INTO users(user_id, username, first_name, active, started_at, updated_at) "
            "VALUES(?, ?, ?, 1, ?, ?) ON CONFLICT(user_id) DO UPDATE SET "
            "username=excluded.username, first_name=excluded.first_name, active=1, updated_at=excluded.updated_at",
            user_id, username, first_name, ts, ts,
        )

    async def set_user_active(self, user_id: int, active: bool) -> None:
        await self._write("UPDATE users SET active=?, updated_at=? WHERE user_id=?", int(active), now(), user_id)

    async def is_started(self, user_id: int) -> bool:
        row = await self._one("SELECT active FROM users WHERE user_id=?", user_id)
        return bool(row and row["active"])

    # ---- channel membership log ------------------------------------------
    async def record_join(self, chat_id: int, user_id: int) -> None:
        await self._write(
            "INSERT INTO channel_members(chat_id, user_id, joined_at, left_at) VALUES(?, ?, ?, NULL) "
            "ON CONFLICT(chat_id, user_id) DO UPDATE SET joined_at=excluded.joined_at, left_at=NULL",
            chat_id, user_id, now(),
        )

    async def record_leave(self, chat_id: int, user_id: int) -> None:
        await self._write(
            "INSERT INTO channel_members(chat_id, user_id, joined_at, left_at) VALUES(?, ?, NULL, ?) "
            "ON CONFLICT(chat_id, user_id) DO UPDATE SET left_at=excluded.left_at",
            chat_id, user_id, now(),
        )

    async def joined_at(self, chat_id: int, user_id: int) -> int | None:
        row = await self._one(
            "SELECT joined_at FROM channel_members WHERE chat_id=? AND user_id=? AND left_at IS NULL",
            chat_id, user_id,
        )
        return int(row["joined_at"]) if row and row["joined_at"] else None

    # ---- votes ------------------------------------------------------------
    async def add_vote(self, mid: int, user_id: int, side: str) -> bool:
        n = await self._write(
            "INSERT OR IGNORE INTO votes(match_id, user_id, side, voted_at) VALUES(?, ?, ?, ?)",
            mid, user_id, side, now(),
        )
        return n == 1

    async def user_vote(self, mid: int, user_id: int) -> str | None:
        row = await self._one("SELECT side FROM votes WHERE match_id=? AND user_id=?", mid, user_id)
        return row["side"] if row else None

    async def match_voters(self, mid: int) -> list[Row]:
        return await self._all(
            "SELECT v.user_id, COALESCE(u.active, 0) AS started FROM votes v "
            "LEFT JOIN users u ON u.user_id = v.user_id WHERE v.match_id=?",
            mid,
        )

    async def remove_votes(self, mid: int, user_ids: list[int]) -> int:
        """Delete votes of `user_ids` in match `mid`; returns how many were removed."""
        if not user_ids:
            return 0
        marks = ",".join("?" * len(user_ids))
        cur = await self.conn.execute(
            f"DELETE FROM votes WHERE match_id=? AND user_id IN ({marks})", (mid, *user_ids)
        )
        removed = cur.rowcount
        if removed:
            await self.conn.execute(
                "UPDATE matches SET removed_votes = removed_votes + ? WHERE id=?", (removed, mid)
            )
        await self.conn.commit()
        return removed

    async def remove_user_open_votes(self, user_id: int, channel_id: int | None = None) -> list[int]:
        """Drop the user's votes in every still-open match (optionally only in
        one channel). Returns the affected match ids."""
        sql = (
            "SELECT v.match_id FROM votes v JOIN matches m ON m.id = v.match_id "
            "JOIN tournaments t ON t.id = m.tournament_id "
            "WHERE v.user_id=? AND m.status='open'"
        )
        args: list[Any] = [user_id]
        if channel_id is not None:
            sql += " AND t.channel_id=?"
            args.append(channel_id)
        mids = [int(r["match_id"]) for r in await self._all(sql, *args)]
        for mid in mids:
            await self.remove_votes(mid, [user_id])
        return mids

    async def vote_counts(self, mid: int) -> tuple[int, int]:
        rows = await self._all(
            "SELECT side, COUNT(*) AS n FROM votes WHERE match_id=? GROUP BY side", mid
        )
        counts = {r["side"]: int(r["n"]) for r in rows}
        return counts.get("a", 0), counts.get("b", 0)
