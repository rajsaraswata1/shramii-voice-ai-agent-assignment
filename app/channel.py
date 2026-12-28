"""The simulated phone line. No real calls are made."""


class ScriptedCall:
    """keys: one entry per dial or menu attempt (None = no answer). replies: free-text answers in order."""

    def __init__(self, keys=(), replies=()):
        self.keys, self.replies = list(keys), list(replies)

    def get_key(self):
        return self.keys.pop(0) if self.keys else None

    def listen(self) -> str:
        return self.replies.pop(0) if self.replies else ""

    def say(self, text: str) -> None:
        pass


class ConsoleCall(ScriptedCall):
    """You play the customer in the terminal."""

    def get_key(self):
        value = input("key (blank = no answer)> ").strip()
        return value or None

    def listen(self) -> str:
        return input("you> ").strip()

    def say(self, text: str) -> None:
        print(f"agent: {text}")
