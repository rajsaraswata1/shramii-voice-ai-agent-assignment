"""Calling agent: dial, play the menu, record every outcome."""
from app import config, rag, rules
from app.agents.common import CallState, Line
from app.models import CustomerDetails

MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
REPLIES = {
    "1": ("confirm", "Thank you, your visit is confirmed. I have a few quick questions."),
    "2": ("cancel", "Your visit has been cancelled. Thank you."),
    "3": ("reschedule", "Sure, let us find another time. I have a few quick questions."),
}
DNC_REPLY = "Understood. We will not call you again. Goodbye."
SAFETY_MESSAGE = ("Please stop using the appliance. Switch off its power only if it is safe to do so. "
                  "If there is fire or a gas leak, leave and call emergency services. A team member will call you urgently.")


def calling_agent(state: CallState, db, channel) -> dict:
    visit, line = state["visit"], Line(channel)
    result = {"outcome": "skipped", "replies": {}, "unanswered": []}
    if visit["do_not_call"]:
        return {**result, "transcript": []}     # never dial a do-not-call customer

    attempt = 0

    def record(key, outcome):
        db.run("INSERT INTO call_responses (run_id,visit_id,attempt,key_pressed,outcome) VALUES (%s,%s,%s,%s,%s)",
                  (state["run_id"], visit["id"], attempt, key, outcome))

    dials = wrong = 0
    while True:
        attempt += 1
        line.say(f"Hello {visit['name']}. {MENU}")
        key = line.key()

        if key is None:
            dials += 1
            record(None, "no_answer")
            result["outcome"] = "no_answer"
            if dials >= config.MAX_DIAL_ATTEMPTS:
                break
            continue

        if key in REPLIES:
            result["outcome"], message = REPLIES[key]
            record(key, result["outcome"])
            line.say(message)
            break

        # Speech instead of a key press.
        if rules.is_do_not_call(key):
            result["outcome"] = "do_not_call"
            record(key, "do_not_call")
            line.say(DNC_REPLY)
            break

        # A spoken emergency, cancellation or "not home" must not be treated as a wrong key.
        spoken = rules.apply_safety_rules(CustomerDetails(), [key])
        if spoken.urgent or spoken.wants_cancel or spoken.will_be_home is False:
            result.update(outcome="spoken_request", details=spoken.model_dump())
            record(key, "spoken_request")
            line.say(SAFETY_MESSAGE if spoken.urgent else "Noted.")
            break

        wrong += 1
        record(key, "invalid_key")
        result["outcome"] = "invalid_key"
        if rules.is_question(key):
            known, answer = rag.answer_question(key)
            line.say(answer)
            if not known:
                result["unanswered"].append(key)
        if wrong >= config.MAX_KEY_ATTEMPTS:
            line.say("Sorry, I could not understand. A team member will contact you.")
            break
        line.say("That is not a valid option.")

    return {**result, "transcript": line.turns}
