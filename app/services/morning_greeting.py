"""Morning-greeting logic for the "มอนิ่ง" wake word.

Three constraints drive the behaviour:

1. **Weekdays only** — the greeting (and its follow-up command) is not sent on
   Saturdays or Sundays (Bangkok time); those days are simply skipped.
2. **One greeting per day** — the bot replies at most once per BKK calendar day,
   keyed on the current date (so it naturally resets at midnight). Repeated
   "มอนิ่ง" messages on the same day are silently ignored.
3. **Use all before repeating** — the 22 greeting sentences, the 3 follow-up
   display commands (standings / a favorite team's fixtures / top scorers) and
   the 4 favorite teams shown inside "โปรแกรม <team>" are each chosen at random
   without repeats; each pool only resets once every option has been sent. The
   "used" sets are persisted in Supabase so they survive Render free-tier
   sleeps/restarts.
"""

import random
from datetime import datetime
from typing import Optional

from app.config import Config
from app.utils.constants import MONING_GREETINGS
from app.utils.helpers import (
    MONING_COMMAND_KINDS,
    MONING_TEAM_KEYS,
    command_for_moning_index,
)
from app.repositories import supabase_client as sc

_DAY_KEY_PREFIX = "moning_greeting_"


def _today_key() -> str:
    return f"{_DAY_KEY_PREFIX}{datetime.now(Config.TZ).strftime('%Y-%m-%d')}"


def _is_weekend() -> bool:
    """Return True on Saturday/Sunday (Bangkok time) — no greeting those days."""
    return datetime.now(Config.TZ).weekday() >= 5


def pick_moning_greeting() -> "tuple[int, str] | None":
    """Return ``(index, text)`` for the next greeting, or ``None`` when nothing
    should be sent (already greeted today, or a weekend)."""
    if _is_weekend():
        return None
    if sc.get_sent_event(_today_key()):
        return None

    count = len(MONING_GREETINGS)
    used = sc.get_moning_used_indices()
    available = [i for i in range(count) if i not in used]
    if not available:
        # Every sentence was used this cycle — reset and start a fresh rotation.
        sc.clear_moning_used()
        available = list(range(count))

    idx = random.choice(available)
    return idx, MONING_GREETINGS[idx]


def commit_moning_greeting(idx: int) -> None:
    """Persist that today's greeting (at ``idx``) has been sent successfully."""
    sc.mark_sent_event(_today_key())
    sc.mark_moning_used(idx)


def _pick_moning_team_index() -> int:
    """Return the next favorite-team rotation index (without repeats)."""
    count = len(MONING_TEAM_KEYS)
    used = sc.get_moning_team_used_indices()
    available = [i for i in range(count) if i not in used]
    if not available:
        # Every favorite team was used this cycle — reset and start fresh.
        sc.clear_moning_team_used()
        available = list(range(count))
    return random.choice(available)


def pick_moning_command() -> "tuple[int, str, int | None]":
    """Return ``(index, command_string, team_index)`` for the display command
    that follows the greeting.

    The command kind rotates through all kinds without repeats. When the kind is
    ``"โปรแกรมทีม"`` the favorite team also rotates without repeats and
    ``team_index`` is the index used for that team (otherwise ``None``).
    """
    count = len(MONING_COMMAND_KINDS)
    used = sc.get_moning_command_used_indices()
    available = [i for i in range(count) if i not in used]
    if not available:
        # Every command kind was used this cycle — reset and start fresh.
        sc.clear_moning_command_used()
        available = list(range(count))

    idx = random.choice(available)
    team_idx = None
    team_key = None
    if MONING_COMMAND_KINDS[idx] == "โปรแกรมทีม":
        team_idx = _pick_moning_team_index()
        team_key = MONING_TEAM_KEYS[team_idx]
    return idx, command_for_moning_index(idx, team_key), team_idx


def commit_moning_command(idx: int, team_idx: Optional[int] = None) -> None:
    """Persist that the display command (at ``idx``) has been sent successfully,
    plus the favorite-team index (``team_idx``) when a team was shown."""
    sc.mark_moning_command_used(idx)
    if team_idx is not None:
        sc.mark_moning_team_used(team_idx)
