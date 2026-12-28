"""The 8 required cases, each on a fresh copy of the mock data."""
import pytest

from app.channel import ScriptedCall
from app.graph import run_call
from app.run import scripted_channels

SCRIPTS = scripted_channels()


def play(db, visit_id, keys=None, replies=None):
    s = SCRIPTS[visit_id]
    return run_call(db, visit_id, ScriptedCall(s["keys"] if keys is None else keys,
                                               s["replies"] if replies is None else replies))


def slot_of(db, visit_id):
    rows = db.run("SELECT slot FROM schedule WHERE visit_id=%s", (visit_id,))
    return rows[0]["slot"] if rows else None


def responses(db):
    return [(r["key_pressed"], r["outcome"]) for r in db.run("SELECT * FROM call_responses ORDER BY id")]


def test_case1_presses_7(db):
    out = play(db, 1)
    assert out["decision"]["needs_human"] and slot_of(db, 1) == "09-11"
    assert responses(db) == [("7", "invalid_key")] * 3


def test_case1b_wrong_key_then_valid_key(db):
    out = play(db, 1, keys=["7", "2"])
    assert out["outcome"] == "cancel" and slot_of(db, 1) is None
    assert responses(db) == [("7", "invalid_key"), ("2", "cancel")]


def test_case2_no_answer(db):
    out = play(db, 2)
    assert out["outcome"] == "no_answer" and out["decision"]["needs_human"]
    assert responses(db) == [(None, "no_answer")] * 2 and slot_of(db, 2) == "09-11"
    assert "details" not in out


def test_case3_confirm_then_not_home(db):
    out = play(db, 3)
    assert out["details"]["will_be_home"] is False
    assert out["decision"]["action"] == "release" and slot_of(db, 3) is None


def test_case4_vague_time_is_not_guessed(db):
    out = play(db, 4)
    assert out["details"]["preferred_slot"] is None and out["details"]["time_certainty"] == "vague"
    assert out["decision"]["needs_human"] and slot_of(db, 4) is None


def test_case5_full_slot(db):
    assert not db.free_technicians("09-11")
    out = play(db, 7)
    assert "full" in out["decision"]["reason"] and out["decision"]["needs_human"]
    assert len(db.run("SELECT * FROM schedule WHERE slot='09-11'")) == 3


def test_case5b_confirmed_customer_keeps_slot_if_other_slot_full(db):
    out = play(db, 7, keys=["1"])
    assert out["decision"]["action"] == "keep" and slot_of(db, 7) == "14-16"


def test_case6_burning_smell(db):
    out = play(db, 5)
    assert out["decision"]["urgent"] and out["decision"]["needs_human"]
    assert any("stop using" in t["text"] for t in out["transcript"])


def test_case7_unknown_price(db):
    out = play(db, 6)
    assert out["unanswered"] == ["How much will the repair cost?"]
    assert any("don't know" in t["text"] for t in out["transcript"])
    assert not any("Rs" in t["text"] for t in out["transcript"])
    assert out["decision"]["needs_human"] and slot_of(db, 6) == "11-13"


def test_case8_do_not_call(db):
    out = play(db, 8)
    assert db.get_visit(8)["do_not_call"]
    assert out["details"]["do_not_call"]
    assert out["transcript"][-1]["text"].endswith("Goodbye.")        # nothing said after that
    db.run("UPDATE visits SET status='booked' WHERE id=8")            # even if rebooked later...
    again = play(db, 8, keys=["1"], replies=[])
    assert again["outcome"] == "skipped" and again["transcript"] == []  # ...they are not dialled


@pytest.mark.parametrize("text", ["Don't call me again", "mujhe dobara phone mat karo", "कॉल मत करना"])
def test_do_not_call_languages_at_menu(db, text):
    out = play(db, 1, keys=[text])
    assert out["outcome"] == "do_not_call" and db.get_visit(1)["do_not_call"]


@pytest.mark.parametrize("text,urgent,slot", [
    ("There is smoke coming from my fridge", True, "09-11"),
    ("cancel my visit", False, None),
    ("I will not be at home", False, None),
])
def test_speech_at_menu_is_not_a_wrong_key(db, text, urgent, slot):
    out = play(db, 1, keys=[text])
    assert out["decision"]["urgent"] is urgent and slot_of(db, 1) == slot


@pytest.mark.parametrize("text", ["I am not going to be home", "kal ghar pe koi nahi hoga",
                                  "मैं घर पर नहीं रहूंगा", "technician mat bhejna"])
def test_other_ways_of_saying_dont_come(db, text):
    out = play(db, 3, replies=[text])
    assert out["decision"]["action"] == "release"


def test_ordinary_words_are_not_flagged(db):
    out = play(db, 9, replies=["AC ghar pe nahi chal raha", "Opposite the fire station", "4 to 6"])
    assert not out["decision"]["urgent"] and out["decision"]["action"] == "keep"
    assert not out["decision"]["needs_human"]
