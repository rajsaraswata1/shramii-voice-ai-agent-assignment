"""LangGraph wiring.

Node parameters are called `db`, not `store`: LangGraph injects its own object into a
parameter named `store`.

call graph:  calling -> (detail) -> decision -> (human_handoff) -> record
day graph:   call_customer (loops over every visit) -> fill_waiting_list
"""
import operator
import uuid
from functools import partial
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.calling import calling_agent
from app.agents.common import CallState, Line
from app.agents.decision import decision_agent, fill_from_waiting_list
from app.agents.detail import detail_agent


def human_handoff(state: CallState, channel) -> dict:
    """Marks the case for a person. The queue is: MongoDB decisions where needs_human is true."""
    line = Line(channel)
    # Do not keep talking to someone who did not answer or asked us to stop.
    silent = state["outcome"] in ("no_answer", "skipped", "do_not_call") or (state.get("details") or {}).get("do_not_call")
    if not silent:
        line.say("A team member will contact you about this.")
    return {"transcript": line.turns}


def record(state: CallState, db) -> dict:
    ids = {"run_id": state["run_id"], "visit_id": state["visit"]["id"],
           "customer_id": state["visit"]["customer_id"]}
    db.log("transcripts", {**ids, "turns": state.get("transcript", [])})
    if state.get("details"):
        db.log("extractions", {**ids, "data": state["details"], "error": state.get("error")})
    db.log("decisions", {**ids, "agent": "decision", "customer": state["visit"]["name"],
                            "outcome": state["outcome"], **state["decision"]})
    return {}


def after_calling(state: CallState) -> str:
    return "detail" if state["outcome"] in ("confirm", "reschedule") else "decision"


def after_decision(state: CallState) -> str:
    return "human_handoff" if state["decision"]["needs_human"] else "record"


def build_call_graph(db, channel, strict: bool = False):
    g = StateGraph(CallState)
    g.add_node("calling", partial(calling_agent, db=db, channel=channel))
    g.add_node("detail", partial(detail_agent, channel=channel, strict=strict))
    g.add_node("decision", partial(decision_agent, db=db))
    g.add_node("human_handoff", partial(human_handoff, channel=channel))
    g.add_node("record", partial(record, db=db))
    g.add_edge(START, "calling")
    g.add_conditional_edges("calling", after_calling, ["detail", "decision"])
    g.add_edge("detail", "decision")
    g.add_conditional_edges("decision", after_decision, ["human_handoff", "record"])
    g.add_edge("human_handoff", "record")
    g.add_edge("record", END)
    return g.compile()


def run_call(db, visit_id: int, channel, run_id: str | None = None, strict: bool = False) -> dict:
    visit = db.get_visit(visit_id)
    if visit["status"] != "booked":
        raise ValueError(f"Visit {visit_id} was already processed (status: {visit['status']}). Reset first.")
    state = {"run_id": run_id or uuid.uuid4().hex[:8], "visit": visit, "transcript": []}
    return build_call_graph(db, channel, strict).invoke(
        state, config={"run_name": f"call-visit-{visit_id}", "metadata": {"visit_id": visit_id}})


class DayState(TypedDict, total=False):
    run_id: str
    queue: list
    results: Annotated[list, operator.add]
    waiting: list


def build_day_graph(db, channel_for):
    """channel_for(visit_id) returns the phone line for that customer."""

    def call_customer(state: DayState) -> dict:
        visit_id, *rest = state["queue"]
        out = run_call(db, visit_id, channel_for(visit_id), state["run_id"])
        return {"queue": rest, "results": [{"visit_id": visit_id, "customer": out["visit"]["name"],
                                            "outcome": out["outcome"], **out["decision"]}]}

    g = StateGraph(DayState)
    g.add_node("call_customer", call_customer)
    g.add_node("fill_waiting_list", lambda s: {"waiting": fill_from_waiting_list(db, s["run_id"])})

    def next_step(s: DayState) -> str:
        return "call_customer" if s["queue"] else "fill_waiting_list"

    g.add_conditional_edges(START, next_step, ["call_customer", "fill_waiting_list"])
    g.add_conditional_edges("call_customer", next_step, ["call_customer", "fill_waiting_list"])
    g.add_edge("fill_waiting_list", END)
    return g.compile()


def run_day(db, channel_for) -> dict:
    queue = db.pending_visit_ids()
    state = {"run_id": uuid.uuid4().hex[:8], "queue": queue, "results": []}
    return build_day_graph(db, channel_for).invoke(
        state, config={"run_name": "tomorrow-schedule", "recursion_limit": len(queue) + 10})
