import time
from datetime import datetime, timedelta
from typing import List
from dataclasses import dataclass
from supabase import create_client
from app.config import Config
from app.utils.logger import logger


@dataclass
class CommitResult:
    success: bool
    event_saved: bool
    score_saved: bool


supabase = None
if Config.SUPABASE_URL and Config.SUPABASE_KEY:
    try:
        supabase = create_client(Config.SUPABASE_URL, Config.SUPABASE_KEY)
        logger.info({"event": "supabase_connected"})
    except Exception as e:
        logger.error({"event": "supabase_failed", "error": str(e)})
else:
    logger.warning({"event": "supabase_not_configured"})


def execute_with_retry(query, max_retries=2):
    if not supabase:
        return None
    for attempt in range(max_retries):
        try:
            return query.execute()
        except Exception as e:
            if attempt == max_retries - 1:
                logger.error(
                    {"event": "supabase_query_failed", "error": str(e), "attempts": max_retries}
                )
                return None
            time.sleep(1)


def db_register_group(gid: str):
    if not supabase or not gid:
        return
    execute_with_retry(supabase.table("football_groups").upsert({"group_id": gid, "active": True}))


def db_get_groups() -> List[str]:
    if not supabase:
        return []
    res = execute_with_retry(
        supabase.table("football_groups").select("group_id").eq("active", True)
    )
    if res and res.data:
        return [r["group_id"] for r in res.data]
    return []


def get_sent_event(key: str) -> bool:
    if not supabase:
        return False
    res = execute_with_retry(supabase.table("sent_events").select("event_key").eq("event_key", key))
    return bool(res and res.data)


def mark_sent_event(key: str):
    if not supabase:
        return
    execute_with_retry(supabase.table("sent_events").upsert({"event_key": key}))


def commit_match_state(
    match_id: str, event_key: str, home_score: int, away_score: int
) -> CommitResult:
    """Simulates an application-level transaction to commit the match state."""
    if not supabase:
        return CommitResult(success=True, event_saved=False, score_saved=False)

    # 1. Mark event as sent
    event_res = execute_with_retry(supabase.table("sent_events").upsert({"event_key": event_key}))
    event_saved = getattr(event_res, "data", None) is not None

    if not event_saved:
        logger.error(
            {
                "event": "split_brain_warning",
                "message": "Failed to save event_key",
                "event_key": event_key,
            }
        )
        return CommitResult(success=False, event_saved=False, score_saved=False)

    # 2. Update match score (atomic upsert to avoid update-miss-then-insert-fail pattern)
    payload = {
        "match_id": match_id,
        "home_score": home_score,
        "away_score": away_score,
        "updated_at": datetime.now(Config.TZ).isoformat(),
    }
    score_res = execute_with_retry(supabase.table("match_scores").upsert(payload))

    score_saved = getattr(score_res, "data", None) is not None
    if not score_saved:
        logger.error(
            {
                "event": "split_brain_warning",
                "message": "Failed to save match score after saving event",
                "match_id": match_id,
            }
        )

    return CommitResult(success=score_saved, event_saved=event_saved, score_saved=score_saved)


def cleanup_sent_events_db():
    if not supabase:
        return
    cutoff = (datetime.now(Config.TZ) - timedelta(hours=24)).isoformat()
    execute_with_retry(
        supabase.table("sent_events")
        .delete()
        .lt("created_at", cutoff)
        .not_.like("event_key", "dome_fc_image_%")
        .not_.like("event_key", "moning_used_%")
        .not_.like("event_key", "moning_command_used_%")
        .not_.like("event_key", "moning_team_used_%")
    )


def get_match_score(match_id: str):
    """Retrieve the last committed score for a match from Supabase.
    Returns (home_score, away_score) tuple or None if not found."""
    if not supabase:
        return None
    try:
        res = execute_with_retry(
            supabase.table("match_scores").select("home_score,away_score").eq("match_id", match_id)
        )
        if res and res.data:
            row = res.data[0]
            return (int(row["home_score"]), int(row["away_score"]))
    except Exception as e:
        logger.error({"event": "get_match_score_failed", "match_id": match_id, "error": str(e)})
    return None


def db_insert_delayed_command(cmd_id: str, target_id: str, command: str, due_at: str):
    """Persist a delayed command so it survives Render free-tier sleeps/restarts."""
    if not supabase:
        return
    try:
        execute_with_retry(
            supabase.table("delayed_commands").insert(
                {
                    "id": cmd_id,
                    "target_id": target_id,
                    "command": command,
                    "due_at": due_at,
                    "status": "pending",
                }
            )
        )
    except Exception as e:
        logger.error({"event": "db_insert_delayed_command_failed", "error": str(e)})


def db_get_due_delayed_commands() -> List[dict]:
    """Return pending delayed commands whose due time has already passed.

    Never raises: any Supabase/query error (e.g. the `delayed_commands` table
    not existing yet) is logged and treated as an empty result so callers like
    /cron/delayed can keep returning 200.
    """
    if not supabase:
        return []
    try:
        now_iso = datetime.now(Config.TZ).isoformat()
        res = execute_with_retry(
            supabase.table("delayed_commands")
            .select("id,target_id,command")
            .eq("status", "pending")
            .lte("due_at", now_iso)
            .order("due_at")
            .limit(50)
        )
        return res.data if (res and res.data) else []
    except Exception as e:
        logger.error({"event": "db_get_due_delayed_commands_failed", "error": str(e)})
        return []


def db_claim_delayed_command(cmd_id: str) -> bool:
    """Atomically claim a delayed command (pending -> sent).

    Returns True when this caller should deliver the command, False when it was
    already delivered. If Supabase is unavailable it returns True so the
    in-process scheduler can still deliver (best-effort, no dedup).
    """
    if not supabase:
        return True
    try:
        res = execute_with_retry(
            supabase.table("delayed_commands")
            .update({"status": "sent"})
            .eq("id", cmd_id)
            .eq("status", "pending")
        )
        if res is not None and res.data:
            return True
        # Not claimed: either already sent, or the insert never happened. Distinguish
        # so a lost insert (brief DB outage) doesn't silently drop the reply.
        res = execute_with_retry(supabase.table("delayed_commands").select("id").eq("id", cmd_id))
        return not (res is not None and res.data)
    except Exception as e:
        logger.error(
            {"event": "db_claim_delayed_command_failed", "cmd_id": cmd_id, "error": str(e)}
        )
        return True  # best-effort: deliver without dedup when Supabase is down


def db_reopen_delayed_command(cmd_id: str):
    """Reset a claimed command to pending so a failed push can be retried."""
    if not supabase:
        return
    try:
        execute_with_retry(
            supabase.table("delayed_commands")
            .update({"status": "pending"})
            .eq("id", cmd_id)
            .eq("status", "sent")
        )
    except Exception as e:
        logger.error(
            {"event": "db_reopen_delayed_command_failed", "cmd_id": cmd_id, "error": str(e)}
        )


# --- "มอนิ่ง" morning-greeting + command/team rotation ------------------------
#
# The 22 greeting sentences, the 3 follow-up display commands and the 4 favorite
# teams ("โปรแกรม <team>") each rotate without repeats. Their "used" state lives
# in ``sent_events`` as ``moning_used_<index>``, ``moning_command_used_<index>``
# and ``moning_team_used_<index>`` rows and is excluded from the 24h cleanup (see
# cleanup_sent_events_db) so it survives Render free-tier restarts — the bot
# never skips an option just because a day was missed.

MONING_USED_PREFIX = "moning_used_"
MONING_COMMAND_USED_PREFIX = "moning_command_used_"
MONING_TEAM_USED_PREFIX = "moning_team_used_"


def _get_used_indices(prefix: str) -> set:
    """Return the set of integer indices already used under ``prefix`` this rotation."""
    if not supabase:
        return set()
    try:
        res = execute_with_retry(
            supabase.table("sent_events").select("event_key").like("event_key", f"{prefix}%")
        )
        used = set()
        if res and res.data:
            for row in res.data:
                key = row.get("event_key", "")
                if key.startswith(prefix):
                    try:
                        used.add(int(key[len(prefix) :]))
                    except ValueError:
                        continue
        return used
    except Exception as e:
        logger.error({"event": "get_used_indices_failed", "prefix": prefix, "error": str(e)})
        return set()


def get_moning_used_indices() -> set:
    """Return the set of morning-greeting indices already used this rotation."""
    return _get_used_indices(MONING_USED_PREFIX)


def mark_moning_used(index: int):
    mark_sent_event(f"{MONING_USED_PREFIX}{index}")


def clear_moning_used():
    if not supabase:
        return
    execute_with_retry(
        supabase.table("sent_events").delete().like("event_key", f"{MONING_USED_PREFIX}%")
    )


def get_moning_command_used_indices() -> set:
    """Return the set of morning-command indices already used this rotation."""
    return _get_used_indices(MONING_COMMAND_USED_PREFIX)


def mark_moning_command_used(index: int):
    mark_sent_event(f"{MONING_COMMAND_USED_PREFIX}{index}")


def clear_moning_command_used():
    if not supabase:
        return
    execute_with_retry(
        supabase.table("sent_events").delete().like("event_key", f"{MONING_COMMAND_USED_PREFIX}%")
    )


def get_moning_team_used_indices() -> set:
    """Return the set of favorite-team indices already used this rotation."""
    return _get_used_indices(MONING_TEAM_USED_PREFIX)


def mark_moning_team_used(index: int):
    mark_sent_event(f"{MONING_TEAM_USED_PREFIX}{index}")


def clear_moning_team_used():
    if not supabase:
        return
    execute_with_retry(
        supabase.table("sent_events").delete().like("event_key", f"{MONING_TEAM_USED_PREFIX}%")
    )
