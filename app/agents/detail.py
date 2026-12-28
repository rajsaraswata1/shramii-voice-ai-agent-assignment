"""Detail agent: ask three questions, answer the customer's questions, extract structured JSON."""
import json

from app import llm, rag, rules
from app.agents.calling import DNC_REPLY, SAFETY_MESSAGE
from app.agents.common import CallState, Line
from app.models import CustomerDetails

QUESTIONS = {
    "appliance_problem": "What problem is the appliance having?",
    "landmark": "Please tell me a landmark near your address.",
    "preferred_slot": "Which time slot do you prefer: 9-11, 11-1, 2-4 or 4-6?",
}
MAX_QUESTIONS_PER_FIELD = 3


def detail_agent(state: CallState, channel, strict: bool = False) -> dict:
    line = Line(channel)
    replies, unanswered, said = {}, list(state.get("unanswered", [])), []

    for field, prompt in QUESTIONS.items():
        stop = False
        for _ in range(MAX_QUESTIONS_PER_FIELD):
            line.say(prompt)
            text = line.listen()
            said.append(text)
            if rules.is_do_not_call(text):
                line.say(DNC_REPLY)
                stop = True
            elif rules.is_urgent(text):
                replies[field] = text
                line.say(SAFETY_MESSAGE)
                stop = True
            elif rules.is_not_home(text) or rules.is_cancel(text):
                line.say("Noted, we will not treat this time as confirmed.")
                stop = True
            elif rules.is_question(text):
                known, answer = rag.answer_question(text)
                line.say(answer)
                if not known:
                    unanswered.append(text)
                continue                    # ask the same field again
            elif text:
                replies[field] = text
            break
        if stop:
            break

    error = None
    try:
        details = llm.extractor().invoke({"replies": json.dumps(replies, ensure_ascii=False)})
    except Exception as exc:                # model down or bad output: keep the call, hand off
        if strict:
            raise
        error, details = f"{type(exc).__name__}: {exc}", CustomerDetails()
    details = rules.apply_safety_rules(details, said)

    return {"replies": replies, "details": details.model_dump(), "unanswered": unanswered,
            "error": error, "transcript": line.turns}
