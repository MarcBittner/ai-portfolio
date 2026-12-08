"""Model access for the two narrow jobs: pick among candidates, draft two sentences."""

from . import llm


class NoModel:
    name = "none"

    def ask(self, system: str, prompt: str, max_tokens: int):
        raise llm.Unavailable("model switched off")


class GatewayModel:
    name = "gateway"

    def __init__(self, visitor: str = ""):
        self.visitor = visitor

    def ask(self, system: str, prompt: str, max_tokens: int):
        return llm.chat(system, prompt, max_tokens, self.visitor)


class Scripted:
    """Eval stand-in: fixed answers keyed by purpose prefix of the prompt."""

    name = "scripted"

    def __init__(self, answers: dict[str, str]):
        self.answers = answers

    def ask(self, system: str, prompt: str, max_tokens: int):
        for key, text in self.answers.items():
            if prompt.startswith(key):
                text = text(prompt) if callable(text) else text
                return llm.Reply(text, "scripted", "scripted", "")
        raise llm.Unavailable("no scripted answer")
