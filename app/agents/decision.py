"""Decision agent: plain rules (no model), so every choice is predictable and explainable."""
from app.agents.common import CallState
from app.models import CustomerDetails, Decision


def decide(state: CallState, slot_is_free) -> Decision:
    """Checks are in priority order: the first one that matches wins."""
    outcome, booked = state["outcome"], state["visit"]["slot"]
    d = CustomerDetails(**state.get("details") or {})
    unanswered = state.get("unanswered") or []

    def make(action, reason, human=False, **extra):
        if unanswered and not human:
            human, reason = True, reason + " FAQ had no answer to the customer's question."
        return Decision(action=action, reason=reason, needs_human=human, **extra)

    if outcome == "skipped":
        return make("keep", "Customer is on the do-not-call list: not dialled, contact another way.", True)
    if d.urgent:
        return make("keep", "Possible safety hazard reported: urgent human callback.", True, urgent=True)
    if d.do_not_call or outcome == "do_not_call":
        if d.wants_cancel or outcome == "cancel":
            return make("release", "Cancelled and asked not to be called again.", False)
        return make("keep", "Asked not to be called again: confirm by a non-phone channel.", True)
    if outcome == "cancel" or d.wants_cancel:
        return make("release", "Customer cancelled the visit.")
    if outcome == "no_answer":
        return make("keep", "No answer after all attempts: slot held until a person follows up.", True)
    if outcome == "invalid_key":
        return make("keep", "No valid key after repeated menus: slot held for human follow-up.", True)
    if d.will_be_home is False:
        return make("release", "Customer will not be home: slot freed, human to rebook.", True)
    if state.get("error"):
        action = "keep" if outcome == "confirm" else "release"
        return make(action, "Could not read the replies automatically: human review.", True)

    target = d.preferred_slot
    if outcome == "confirm":
        if target and target != booked:
            if slot_is_free(target):
                return make("move", f"Confirmed and asked for {target}, which is free.", target_slot=target)
            return make("keep", f"Asked for {target} but it is full: kept {booked}, human to discuss.", True)
        if d.time_certainty == "vague":
            return make("keep", f"Time preference is unclear: kept {booked}, human to check.", True)
        if not d.appliance_problem or not d.landmark:
            return make("keep", "Confirmed, but problem or landmark is missing.", True)
        return make("keep", f"Confirmed for {booked}.")

    # reschedule: the customer does not want the booked time
    if target == booked:
        return make("keep", f"Asked to reschedule but chose the same {booked} slot: human to check.", True)
    if not target:
        return make("release", "Wants another time but did not name one clear slot: human to rebook.", True)
    if not slot_is_free(target):
        return make("release", f"Requested slot {target} is full: old slot freed, human to offer another.", True)
    return make("move", f"Rescheduled to free slot {target}.", target_slot=target)


def decision_agent(state: CallState, db) -> dict:
    visit = state["visit"]
    decision = decide(state, lambda slot: bool(db.free_technicians(slot)))

    if decision.action == "move" and not db.move(visit["id"], decision.target_slot, decision.reason):
        decision = Decision(action="keep", needs_human=True,
                            reason=f"Slot {decision.target_slot} was taken just now: human to offer another.")
    if decision.action == "release":
        db.release(visit["id"])
    if decision.action == "keep":
        status = "needs_review" if decision.needs_human else "confirmed"
        db.keep(visit["id"], status, decision.reason)

    if decision.needs_human:
        visit_status = "needs_human"
    elif decision.action == "release":
        visit_status = "cancelled"
    elif decision.action == "move":
        visit_status = "rescheduled"
    else:
        visit_status = "confirmed"
    db.run("UPDATE visits SET status=%s WHERE id=%s", (visit_status, visit["id"]))

    if state["outcome"] == "do_not_call" or (state.get("details") or {}).get("do_not_call"):
        db.run("UPDATE customers SET do_not_call=TRUE WHERE id=%s", (visit["customer_id"],))

    return {"decision": decision.model_dump()}


def fill_from_waiting_list(db, run_id: str) -> list[dict]:
    """Give free slots to waiting customers, longest waiting first, only in slots they asked for."""
    results = []
    waiting = db.run("SELECT w.*, c.name FROM waiting_list w JOIN customers c ON c.id=w.customer_id "
                        "WHERE w.status='waiting' AND NOT c.do_not_call ORDER BY w.id")
    for person in waiting:
        reason = "No free slot matches their preference: stays on the waiting list."
        for slot in person["preferred_slots"].split(","):
            booked = any(
                db.book(tech, slot, person["customer_id"], None, "pending_confirmation",
                           "From waiting list: confirm before dispatch.")
                for tech in db.free_technicians(slot))
            if booked:
                db.run("UPDATE waiting_list SET status='offered' WHERE id=%s", (person["id"],))
                reason = f"Given free slot {slot}; must be confirmed before a technician is sent."
                break
        entry = {"run_id": run_id, "agent": "decision", "visit_id": None, "customer_id": person["customer_id"],
                 "customer": person["name"], "reason": reason, "needs_human": False, "urgent": False}
        db.log("decisions", entry)
        results.append(entry)
    return results
