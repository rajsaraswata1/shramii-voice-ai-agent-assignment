import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from langchain_core.runnables import RunnableLambda
from langchain_core.tracers.context import collect_runs

from app import config, llm, rag, rules
from app.channel import ScriptedCall
from app.db import Store
from app.graph import run_call, run_day
from app.models import CustomerDetails
from app.run import scripted_channels


def test_same_technician_slot_cannot_be_booked_twice(db):
    assert db.book(3, "14-16", 11, None, "x", "first") is True   # Sunita is free at 14-16
    assert db.book(3, "14-16", 12, None, "x", "second") is False
    assert db.free_technicians("09-11") == []
    assert db.move(7, "09-11", "try full slot") is False


def test_concurrent_bookings_only_one_wins(db):
    if db.mode != "server":
        pytest.skip("needs PostgreSQL: STORAGE=server")
    tech = db.free_technicians("14-16")[0]
    others = [Store(), Store()]                     # two separate connections
    with ThreadPoolExecutor(2) as pool:
        won = list(pool.map(lambda i: others[i].book(tech, "14-16", 11 + i, None, "x", "race"), range(2)))
    assert sorted(won) == [False, True]


def test_full_day(db):
    scripts = scripted_channels()
    result = run_day(db, lambda v: ScriptedCall(scripts[v]["keys"], scripts[v]["replies"]))
    rows = db.schedule()
    assert len(result["results"]) == 10
    assert len({(r["technician"], r["slot"]) for r in rows}) == len(rows) <= 12
    assert len({r["customer"] for r in rows}) == len(rows)
    assert all(r["reason"] and "\n" not in r["reason"] for r in result["results"] + result["waiting"])
    assert {c["visit_id"] for c in db.cases_for_human()} == {1, 2, 3, 4, 5, 6, 8}
    assert db.pending_visit_ids() == []             # a second run would not call anyone again


@pytest.mark.parametrize("text,slot,certainty", [
    ("9 to 11", "09-11", "exact"), ("2-4 works", "14-16", "exact"), ("shaam 4 baje", "16-18", "exact"),
    ("11 to 1 is fine", "11-13", "exact"), ("after lunch, maybe", None, "vague"), ("after 2", None, "vague"),
    ("not 9-11", None, "vague"), ("10 to 4", None, "vague"), ("day after tomorrow 10", None, "vague"),
    ("ok", None, "none"),
])
def test_parse_slot(text, slot, certainty):
    assert rules.parse_slot(text) == (slot, certainty)


def test_rag():
    assert rag.answer_question("What is the visit charge?")[1].startswith("The visit and inspection")
    assert "599" in rag.answer_question("How much is AC general service?")[1]
    for unknown in ["How much will the repair cost?", "AC repair cost?", "Do you sell new fridges?"]:
        assert rag.answer_question(unknown)[0] is False, unknown


def test_jsonl_examples():
    lines = (config.ROOT / "data" / "examples.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 10
    for line in lines:
        user, target = (m["content"] for m in json.loads(line)["messages"])
        expected = CustomerDetails.model_validate_json(target)
        got = llm.extractor().invoke({"replies": user})
        got = rules.apply_safety_rules(got, list(json.loads(user).values()))
        for field in ("preferred_slot", "time_certainty", "urgent", "do_not_call", "will_be_home"):
            if field in ("preferred_slot", "time_certainty") and "preferred_slot" not in json.loads(user):
                continue
            assert getattr(got, field) == getattr(expected, field), (user, field)


def _broken_extractor():
    def fail(_):
        raise TimeoutError("simulated model timeout")
    return RunnableLambda(fail, name="broken_extractor")


def test_model_failure_goes_to_human(db, monkeypatch):
    monkeypatch.setattr(llm, "extractor", _broken_extractor)
    s = scripted_channels()[9]
    out = run_call(db, 9, ScriptedCall(s["keys"], s["replies"]))
    assert out["decision"]["needs_human"] and "TimeoutError" in out["error"]


def test_strict_mode_makes_the_trace_fail(db, monkeypatch):
    monkeypatch.setattr(llm, "extractor", _broken_extractor)
    s = scripted_channels()[9]
    with collect_runs() as runs, pytest.raises(TimeoutError):
        run_call(db, 9, ScriptedCall(s["keys"], s["replies"]), strict=True)
    assert "TimeoutError" in runs.traced_runs[0].error


def test_live_model_wiring_with_a_stub(monkeypatch):
    """No API key here, so this only checks the prompt -> structured model chain is wired up."""
    seen = {}

    class Stub:
        def with_structured_output(self, schema):
            def call(prompt):
                seen["messages"] = prompt.to_messages()
                return schema(preferred_slot="09-11")
            return RunnableLambda(call)

    monkeypatch.setenv("LLM_MODEL", "openai:stub")
    monkeypatch.setattr("langchain.chat_models.init_chat_model", lambda *a, **k: Stub())
    assert llm.extractor().invoke({"replies": "{}"}).preferred_slot == "09-11"
    assert len(seen["messages"]) == 2
