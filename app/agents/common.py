from typing import Annotated, Optional, TypedDict
import operator


class CallState(TypedDict, total=False):
    """Shared state that flows through the call graph."""
    run_id: str
    visit: dict
    outcome: str          # confirm / cancel / reschedule / no_answer / invalid_key / do_not_call / spoken_request / skipped
    replies: dict         # field name -> what the customer said
    details: dict         # CustomerDetails
    unanswered: list      # questions the FAQ could not answer
    error: Optional[str]
    decision: dict        # Decision
    transcript: Annotated[list, operator.add]   # every node appends lines


class Line:
    """Speak/listen helper that records each turn for the transcript."""

    def __init__(self, channel):
        self.channel, self.turns = channel, []

    def say(self, text: str) -> None:
        self.channel.say(text)
        self.turns.append({"who": "agent", "text": text})

    def heard(self, text) -> None:
        self.turns.append({"who": "customer", "text": text})

    def key(self):
        key = self.channel.get_key()
        self.heard("<no answer>" if key is None else key)
        return key

    def listen(self) -> str:
        text = self.channel.listen()
        self.heard(text)
        return text
