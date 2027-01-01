"""The rule for one live session. It has no clock and no network, so the order of arrival cannot change it."""

CHECKS = [
    ("live", "A live person is there"),
    ("picture", "The picture is not faked"),
    ("identity", "It is the right person"),
    ("pressure", "Nobody is pressuring them"),
    ("consent", "They said yes to this amount and payee"),
]
NAMES = [name for name, _ in CHECKS]
RESULTS = ("pass", "fail", "hold")


class Session:
    def __init__(self):
        self.answers: dict[str, str] = {}
        self.verdict: str | None = None

    def pending(self) -> list[str]:
        return [] if self.verdict else [n for n in NAMES if n not in self.answers]

    def answer(self, name: str, result: str) -> str | None:
        """The first answer to a check counts. Anything after the verdict is ignored."""
        if self.verdict or name in self.answers:
            return self.verdict
        if name not in NAMES or result not in RESULTS:
            raise ValueError(f"unknown answer {name}={result}")
        self.answers[name] = result
        if result == "fail":
            self.verdict = "refused"
        elif len(self.answers) == len(NAMES):
            self.verdict = "held" if "hold" in self.answers.values() else "approved"
        return self.verdict

    def expire(self) -> str:
        """Time is up. What never answered is not a yes."""
        self.verdict = self.verdict or "held"
        return self.verdict

    def state(self) -> dict:
        return {"answers": dict(self.answers), "verdict": self.verdict}

    @classmethod
    def restore(cls, state: dict) -> "Session":
        s = cls()
        s.answers, s.verdict = dict(state["answers"]), state["verdict"]
        return s
