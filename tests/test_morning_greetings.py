"""Tests for the "มอนิ่ง" morning-greeting wake word logic."""

from app.utils.constants import DELAYED_WAKE_WORDS, MONING_GREETINGS, MONING_WAKE_WORDS
from app.repositories import supabase_client as sc
from app.services import morning_greeting as mg


def _install_fake_sc(monkeypatch):
    """Point the Supabase helpers at in-memory state for deterministic tests."""
    state = {"sent_today": False, "used": set(), "cmd_used": set(), "team_used": set()}
    # Treat every day as a weekday so greeting tests don't depend on the clock.
    monkeypatch.setattr(mg, "_is_weekend", lambda: False)

    def get_sent_event(key):
        return state["sent_today"] if key.startswith("moning_greeting_") else False

    def mark_sent_event(key):
        if key.startswith("moning_greeting_"):
            state["sent_today"] = True

    monkeypatch.setattr(sc, "get_sent_event", get_sent_event)
    monkeypatch.setattr(sc, "mark_sent_event", mark_sent_event)
    monkeypatch.setattr(sc, "get_moning_used_indices", lambda: set(state["used"]))
    monkeypatch.setattr(sc, "mark_moning_used", lambda idx: state["used"].add(idx))
    monkeypatch.setattr(sc, "clear_moning_used", lambda: state["used"].clear())
    monkeypatch.setattr(sc, "get_moning_command_used_indices", lambda: set(state["cmd_used"]))
    monkeypatch.setattr(sc, "mark_moning_command_used", lambda idx: state["cmd_used"].add(idx))
    monkeypatch.setattr(sc, "clear_moning_command_used", lambda: state["cmd_used"].clear())
    monkeypatch.setattr(sc, "get_moning_team_used_indices", lambda: set(state["team_used"]))
    monkeypatch.setattr(sc, "mark_moning_team_used", lambda idx: state["team_used"].add(idx))
    monkeypatch.setattr(sc, "clear_moning_team_used", lambda: state["team_used"].clear())
    return state


def test_moning_wake_word_constant():
    assert "มอนิ่ง" in MONING_WAKE_WORDS
    assert "มอนิ่ง" in DELAYED_WAKE_WORDS


def test_moning_greetings_have_twenty_two_unique_sentences():
    assert len(MONING_GREETINGS) == 22
    assert len(set(MONING_GREETINGS)) == 22


def test_pick_returns_valid_greeting(monkeypatch):
    _install_fake_sc(monkeypatch)
    idx, text = mg.pick_moning_greeting()
    assert 0 <= idx < len(MONING_GREETINGS)
    assert text == MONING_GREETINGS[idx]


def test_pick_returns_none_when_already_sent_today(monkeypatch):
    state = _install_fake_sc(monkeypatch)
    idx, _ = mg.pick_moning_greeting()
    mg.commit_moning_greeting(idx)
    assert state["sent_today"] is True
    # Second call the same day is ignored.
    assert mg.pick_moning_greeting() is None


def test_no_greeting_on_weekend(monkeypatch):
    _install_fake_sc(monkeypatch)
    monkeypatch.setattr(mg, "_is_weekend", lambda: True)
    assert mg.pick_moning_greeting() is None


def test_rotation_uses_all_before_repeat(monkeypatch):
    state = _install_fake_sc(monkeypatch)
    seen = set()
    count = len(MONING_GREETINGS)
    # Simulate one greeting each day.
    for _ in range(count):
        idx, _ = mg.pick_moning_greeting()
        assert idx not in seen
        seen.add(idx)
        mg.commit_moning_greeting(idx)
        state["sent_today"] = False  # reset for the next day
    assert seen == set(range(count))
    assert len(state["used"]) == count

    # On the next day the pool resets for a fresh random cycle.
    idx, _ = mg.pick_moning_greeting()
    assert 0 <= idx < count
    assert state["used"] == set()


def test_command_rotation_uses_all_three_before_repeat(monkeypatch):
    from app.utils.helpers import MONING_TEAM_KEYS

    state = _install_fake_sc(monkeypatch)
    seen = set()
    # Simulate 3 days, one command each day.
    for _ in range(3):
        idx, cmd, team_idx = mg.pick_moning_command()
        assert idx not in seen
        seen.add(idx)
        if idx == 1:  # "โปรแกรมทีม" — a rotating team is attached.
            assert team_idx is not None
            assert cmd == f"โปรแกรม {MONING_TEAM_KEYS[team_idx]}"
        else:
            assert team_idx is None
            assert cmd in {"ตาราง", "ดาวซัลโว"}
        mg.commit_moning_command(idx, team_idx)
    assert seen == set(range(3))
    assert len(state["cmd_used"]) == 3
    assert len(state["team_used"]) == 1  # "โปรแกรมทีม" appeared exactly once.

    # On the 4th day the pool resets for a fresh random cycle.
    idx, cmd, team_idx = mg.pick_moning_command()
    assert 0 <= idx < 3
    assert state["cmd_used"] == set()


def test_team_rotation_uses_all_four_before_repeat(monkeypatch):
    from app.utils.helpers import MONING_TEAM_KEYS

    state = _install_fake_sc(monkeypatch)
    seen = set()
    # "โปรแกรมทีม" is the only kind that advances the team pool.
    for _ in range(len(MONING_TEAM_KEYS)):
        team_idx = mg._pick_moning_team_index()
        assert team_idx not in seen
        seen.add(team_idx)
        mg.commit_moning_command(0, team_idx)
    assert seen == set(range(len(MONING_TEAM_KEYS)))
    assert len(state["team_used"]) == len(MONING_TEAM_KEYS)

    # Once every team was shown the pool resets for a fresh random cycle.
    team_idx = mg._pick_moning_team_index()
    assert 0 <= team_idx < len(MONING_TEAM_KEYS)
    assert state["team_used"] == set()


def test_deliver_moning_pushes_and_commits(monkeypatch):
    from app.handlers import message_handler as mh

    pushed = []
    committed = []
    command_committed = []

    def fake_push(target, msg):
        pushed.append((target, msg))
        return True

    monkeypatch.setattr(mh, "pick_moning_greeting", lambda: (2, "สวัสดีครับ"))
    monkeypatch.setattr(mh, "pick_moning_command", lambda: (0, "ตาราง", None))
    monkeypatch.setattr(mh, "handle_command", lambda cmd: {"type": "bubble"})
    monkeypatch.setattr(mh, "push_to", fake_push)
    monkeypatch.setattr(mh, "commit_moning_greeting", committed.append)
    monkeypatch.setattr(
        mh, "commit_moning_command", lambda idx, team_idx: command_committed.append((idx, team_idx))
    )

    assert mh._deliver_moning("job_1", "target_1") is True
    assert pushed == [("target_1", ["สวัสดีครับ", {"type": "bubble"}])]
    assert committed == [2]
    assert command_committed == [(0, None)]


def test_deliver_moning_still_sends_greeting_when_command_fails(monkeypatch):
    from app.handlers import message_handler as mh

    pushed = []

    def fake_push(target, msg):
        pushed.append((target, msg))
        return True

    def boom(cmd):
        raise RuntimeError("boom")

    monkeypatch.setattr(mh, "pick_moning_greeting", lambda: (0, "สวัสดีครับ"))
    monkeypatch.setattr(mh, "pick_moning_command", lambda: (1, "โปรแกรม liverpool", 2))
    monkeypatch.setattr(mh, "handle_command", boom)
    monkeypatch.setattr(mh, "push_to", fake_push)
    monkeypatch.setattr(mh, "commit_moning_greeting", lambda idx: None)
    monkeypatch.setattr(mh, "commit_moning_command", lambda idx, team_idx: None)

    assert mh._deliver_moning("job_3", "target_3") is True
    assert pushed == [("target_3", ["สวัสดีครับ"])]


def test_deliver_moning_skips_when_already_sent(monkeypatch):
    from app.handlers import message_handler as mh

    pushed = []
    monkeypatch.setattr(mh, "pick_moning_greeting", lambda: None)
    monkeypatch.setattr(mh, "push_to", lambda *a: pushed.append(a) or True)

    assert mh._deliver_moning("job_2", "target_2") is True
    assert pushed == []
