from app.utils.helpers import extract_command, extract_delayed_command, safe_url
from app.utils.constants import (
    BOT_PREFIX,
    DEFAULT_LOGO,
    DELAYED_WAKE_WORDS,
    DELAYED_RESPONSE_MINUTES,
)


def test_extract_command():
    text = f"{BOT_PREFIX} ตาราง"
    assert extract_command(text) == "ตาราง"


def test_extract_command_prefix_variants():
    # Canonical prefix + common misspellings all resolve to the same command.
    assert extract_command("บอตเว้ย ตาราง") == "ตาราง"
    assert extract_command("บอตโว๊ย ตาราง") == "ตาราง"
    assert extract_command("บอตโว้ย ตาราง") == "ตาราง"


def test_extract_delayed_command():
    # Bare delayed wake word resolves to an empty command.
    assert extract_delayed_command("-- ได้รม --") == ""
    assert extract_delayed_command("ได้รม") == ""
    # A command after the delayed wake word is still extracted.
    assert extract_delayed_command("-- ได้รม -- ตาราง") == "ตาราง"

    # Additional delayed wake words behave identically to "ได้รม".
    assert extract_delayed_command("-- เห็ด --") == ""
    assert extract_delayed_command("-- เห็ด -- ตาราง") == "ตาราง"
    assert extract_delayed_command("-- โคย --") == ""
    assert extract_delayed_command("-- โคย -- ตาราง") == "ตาราง"


def test_delayed_wake_word_constants():
    assert "ได้รม" in DELAYED_WAKE_WORDS
    assert "เห็ด" in DELAYED_WAKE_WORDS
    assert "มอนิ่ง" in DELAYED_WAKE_WORDS
    assert "โคย" in DELAYED_WAKE_WORDS
    assert DELAYED_RESPONSE_MINUTES == 4


def test_pick_random_delayed_command():
    from app.utils.helpers import pick_random_delayed_command
    from app.utils.teams import TEAM_ALIASES

    valid = {"ตาราง", "โปรแกรม", "ดาวซัลโว"} | {f"โปรแกรม {key}" for key in TEAM_ALIASES}

    # Every returned command must be one handle_command() understands.
    for _ in range(100):
        assert pick_random_delayed_command() in valid

    # All four command families are reachable.
    seen = {pick_random_delayed_command() for _ in range(500)}
    assert "ตาราง" in seen
    assert "โปรแกรม" in seen
    assert "ดาวซัลโว" in seen
    assert any(c.startswith("โปรแกรม ") for c in seen)


def test_command_for_moning_index():
    from app.utils.helpers import MONING_COMMAND_KINDS, MONING_TEAM_KEYS, command_for_moning_index
    from app.utils.teams import TEAM_ALIASES

    assert len(MONING_COMMAND_KINDS) == 3
    assert len(MONING_TEAM_KEYS) == 4
    assert set(MONING_TEAM_KEYS) == set(TEAM_ALIASES)

    # Fixed kinds map to their exact command strings.
    assert command_for_moning_index(0) == "ตาราง"
    assert command_for_moning_index(2) == "ดาวซัลโว"

    # "โปรแกรมทีม" resolves to a random favorite team's fixtures command.
    for _ in range(100):
        cmd = command_for_moning_index(1)
        assert cmd.startswith("โปรแกรม ")
        assert cmd.split(" ", 1)[1] in TEAM_ALIASES

    # An explicit team_key pins the command to that team.
    assert command_for_moning_index(1, team_key="liverpool") == "โปรแกรม liverpool"


def test_safe_url():
    assert safe_url("http://example.com") == "https://example.com"
    assert safe_url("https://example.com") == "https://example.com"
    assert safe_url("ftp://example.com") == DEFAULT_LOGO

    # Test UK country name mapping
    assert safe_url(None, "Scotland") == "https://flagcdn.com/w160/gb-sct.png"
    assert safe_url(None, "England") == "https://flagcdn.com/w160/gb-eng.png"
    assert safe_url(None, "Wales") == "https://flagcdn.com/w160/gb-wls.png"
    assert safe_url(None, "Northern Ireland") == "https://flagcdn.com/w160/gb-nir.png"

    # Test UK country URL mapping (Area IDs)
    assert (
        safe_url("https://crests.thefootball-data.org/2000.svg")
        == "https://flagcdn.com/w160/gb-sct.png"
    )
    assert (
        safe_url("https://crests.thefootball-data.org/2000.png")
        == "https://flagcdn.com/w160/gb-sct.png"
    )
    assert (
        safe_url("https://crests.thefootball-data.org/2072.svg")
        == "https://flagcdn.com/w160/gb-eng.png"
    )
    assert (
        safe_url("https://crests.thefootball-data.org/2264.svg")
        == "https://flagcdn.com/w160/gb-wls.png"
    )
    assert (
        safe_url("https://crests.thefootball-data.org/2163.svg")
        == "https://flagcdn.com/w160/gb-nir.png"
    )

    # Test SVG conversion via images.weserv.nl with URL encoding (':' becomes '%3A', '/' remains '/')
    assert (
        safe_url("https://example.com/logo.svg")
        == "https://images.weserv.nl/?url=https://example.com/logo.svg&format=png"
    )

    # Test collision prevention (Germany team ID 759 should NOT map to Scotland)
    assert (
        safe_url("https://crests.thefootball-data.org/759.svg")
        == "https://images.weserv.nl/?url=https://crests.thefootball-data.org/759.svg&format=png"
    )
    assert (
        safe_url("https://crests.thefootball-data.org/759.svg", "Germany")
        == "https://images.weserv.nl/?url=https://crests.thefootball-data.org/759.svg&format=png"
    )


def test_match_state_manager_ttl():
    import time
    from app.services.match_state_manager import MatchStateManager

    mgr = MatchStateManager()

    # 1. Add some active state
    mgr.commit_memory("match1", 1, 0, scorer="Salah", minute="45")
    mgr.register_event_failure("match1-1-0", is_fatal=False)

    # Verify they exist
    assert mgr.get_score("match1") == (1, 0)
    assert mgr.can_retry_event("match1-1-0") is False  # Because it just failed and has backoff

    # 2. Run cleanup with a very long threshold (e.g. 10 seconds). Nothing should be evicted.
    mgr.cleanup_expired_states(max_age_seconds=10.0)
    assert mgr.get_score("match1") == (1, 0)
    assert "match1-1-0" in mgr._failed_events

    # 3. Sleep a bit and run cleanup with 0.01 threshold
    time.sleep(0.05)
    mgr.cleanup_expired_states(max_age_seconds=0.01)

    # Verify everything got evicted/purged!
    assert mgr.get_score("match1") is None
    assert mgr.get_last_scorer("match1") == ""
    assert "match1-1-0" not in mgr._failed_events


def test_match_state_manager_isolation_and_boundary():
    from app.services.match_state_manager import MatchStateManager

    mgr = MatchStateManager()

    # --- Isolation Test Case ---
    # Add states for match_1 and match_2
    mgr.commit_memory("match_1", 1, 0, scorer="Salah", minute="45")
    mgr.register_event_failure("match_1-1-0", is_fatal=False)
    mgr.mark_in_flight("match_1-1-0")

    mgr.commit_memory("match_2", 0, 1, scorer="Saka", minute="12")
    mgr.register_event_failure("match_2-0-1", is_fatal=False)
    mgr.mark_in_flight("match_2-0-1")

    # Clean up match_1
    mgr.cleanup_match("match_1")

    # Verify match_1 is completely deleted
    assert mgr.get_score("match_1") is None
    assert "match_1-1-0" not in mgr._failed_events
    assert "match_1-1-0" not in mgr._in_flight

    # Verify match_2 is completely unaffected and remains untouched
    assert mgr.get_score("match_2") == (0, 1)
    assert "match_2-0-1" in mgr._failed_events
    assert "match_2-0-1" in mgr._in_flight

    # --- Delimiter Boundary Prefix Test Case ---
    # fid = "12". Add states for "12" and "123"
    mgr.commit_memory("12", 2, 2)
    mgr.register_event_failure("12-2-2", is_fatal=False)

    mgr.commit_memory("123", 3, 3)
    mgr.register_event_failure("123-3-3", is_fatal=False)

    # Clean up match "12"
    mgr.cleanup_match("12")

    # Verify match "12" is deleted
    assert mgr.get_score("12") is None
    assert "12-2-2" not in mgr._failed_events

    # Verify match "123" is untouched (not deleted despite having "12" prefix)
    assert mgr.get_score("123") == (3, 3)
    assert "123-3-3" in mgr._failed_events


def test_match_state_manager_max_retries():
    from app.services.match_state_manager import MatchStateManager

    mgr = MatchStateManager()
    event_key = "match1-1-0"

    # Register 1st and 2nd failures -> should return False (not abandoned, continue retry)
    assert mgr.register_event_failure(event_key, is_fatal=False) is False
    assert event_key in mgr._failed_events

    assert mgr.register_event_failure(event_key, is_fatal=False) is False
    assert event_key in mgr._failed_events

    # Register 3rd failure -> should hit MAX_RETRIES = 3, immediately pop, and return True (abandoned)
    assert mgr.register_event_failure(event_key, is_fatal=False) is True
    assert event_key not in mgr._failed_events  # Popped immediately!


def test_is_watched_match():
    from app.utils.helpers import is_watched_match
    from app.utils.constants import WC_CODE

    # England should be watched
    assert is_watched_match("England", "Wales", WC_CODE) is True
    # Brazil, Germany, Scotland should be watched
    assert is_watched_match("Brazil", "Argentina", WC_CODE) is True
    assert is_watched_match("Germany", "Spain", WC_CODE) is True
    assert is_watched_match("Scotland", "Hungary", WC_CODE) is True
    # Other random team should not be watched
    assert is_watched_match("Belgium", "Japan", WC_CODE) is False


def test_schedule_delayed_reply(monkeypatch):
    from app.handlers import message_handler as mh

    # Avoid real Supabase calls during the test.
    monkeypatch.setattr(mh, "db_insert_delayed_command", lambda *a, **k: None)

    # No target -> schedules nothing (no crash).
    mh.schedule_delayed_reply("", "ตาราง")
    assert not any(j.func is mh._delayed_work for j in mh.scheduler.get_jobs())

    # Valid target -> schedules a one-off date job carrying (job_id, target, cmd).
    mh.schedule_delayed_reply("target_123", "ตาราง")
    delayed_jobs = [j for j in mh.scheduler.get_jobs() if j.func is mh._delayed_work]
    assert any(
        len(j.args) == 3 and j.args[1] == "target_123" and j.args[2] == "ตาราง"
        for j in delayed_jobs
    )

    # Clean up so this test leaves no dangling job behind.
    for j in delayed_jobs:
        mh.scheduler.remove_job(j.id)
