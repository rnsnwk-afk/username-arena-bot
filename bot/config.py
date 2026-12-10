from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timezone, tzinfo

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    bot_token: str
    db_path: str
    admin_ids: frozenset[int]
    tz: tzinfo
    vote_refresh_delay: float
    max_participants: int
    require_subscription: bool
    min_sub_minutes: int
    vote_cooldown: float
    styler_session: str | None
    styler_api_id: int | None
    styler_api_hash: str | None


def _load_tz(name: str) -> tzinfo:
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(name)
    except Exception:
        return timezone.utc


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN не задан (см. .env.example)")
    admin_ids = frozenset(
        int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x
    )
    return Config(
        bot_token=token,
        db_path=os.getenv("DB_PATH", "tournament.db"),
        admin_ids=admin_ids,
        tz=_load_tz(os.getenv("TZ_NAME", "Europe/Moscow")),
        vote_refresh_delay=float(os.getenv("VOTE_REFRESH_DELAY", "1.5")),
        max_participants=int(os.getenv("MAX_PARTICIPANTS", "64")),
        require_subscription=os.getenv("REQUIRE_SUBSCRIPTION", "1") == "1",
        min_sub_minutes=int(os.getenv("MIN_SUB_MINUTES", "0")),
        vote_cooldown=float(os.getenv("VOTE_COOLDOWN", "0.8")),
        styler_session=os.getenv("STYLER_SESSION") or None,
        styler_api_id=int(os.getenv("STYLER_API_ID", "0")) or None,
        styler_api_hash=os.getenv("STYLER_API_HASH") or None,
    )
