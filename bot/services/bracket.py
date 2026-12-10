"""Pure bracket logic, no Telegram or DB: easy to unit-test."""
from __future__ import annotations

import random
import re

USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")


def normalize_username(raw: str) -> str | None:
    """'@Some_Name' / 't.me/Some_Name' / 'Some_Name' -> 'Some_Name', or None if invalid."""
    name = raw.strip()
    for prefix in ("https://", "http://"):
        if name.lower().startswith(prefix):
            name = name[len(prefix):]
    if name.lower().startswith("t.me/"):
        name = name[5:]
    name = name.lstrip("@").strip("/")
    if not USERNAME_RE.match(name) or name.endswith("_") or "__" in name:
        return None
    return name


def parse_usernames(text: str) -> tuple[list[str], list[str]]:
    """Split free-form admin input into (valid unique usernames, rejected tokens)."""
    good: list[str] = []
    bad: list[str] = []
    seen: set[str] = set()
    for token in re.split(r"[\s,;]+", text):
        if not token:
            continue
        name = normalize_username(token)
        if name is None:
            bad.append(token)
        elif name.lower() not in seen:
            seen.add(name.lower())
            good.append(name)
    return good, bad


def make_pairs(players: list[str], *, shuffle: bool, rng: random.Random | None = None) -> list[tuple[str, str | None]]:
    """Pair players for one stage. An odd player out gets a bye (None)."""
    order = list(players)
    if shuffle:
        (rng or random).shuffle(order)
    pairs: list[tuple[str, str | None]] = []
    for i in range(0, len(order), 2):
        pairs.append((order[i], order[i + 1] if i + 1 < len(order) else None))
    return pairs


def decide(a: str, b: str, votes_a: int, votes_b: int, rng: random.Random | None = None) -> tuple[str, bool]:
    """Return (winner, decided_by_lot)."""
    if votes_a > votes_b:
        return a, False
    if votes_b > votes_a:
        return b, False
    return (rng or random).choice((a, b)), True


def stage_title(players_left: int, stage: int) -> str:
    if players_left <= 2:
        return "Финал"
    if players_left <= 4:
        return "Полуфинал"
    if players_left <= 8:
        return "Четвертьфинал"
    return f"Этап {stage}"
