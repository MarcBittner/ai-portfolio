from dataclasses import dataclass, field


class PartnerTimeout(Exception):
    pass


class PartnerDown(Exception):
    pass


SCENARIOS = {
    "ok": "Both partners healthy.",
    "timeout_then_ok": "Primary times out after it accepted the payout; the retry must not pay twice.",
    "partial_fill": "Primary fills 60% and stops; the rest goes to the secondary route.",
    "primary_outage": "Primary is down; the payout fails over to the secondary route.",
    "total_outage": "Both partners down; the payout fails and the hold is reversed.",
}


@dataclass
class Partner:
    name: str
    paid: dict[str, int] = field(default_factory=dict)
    calls: int = 0

    def pay(self, reference: str, amount: int, mode: str, attempt: int) -> int:
        self.calls += 1
        if mode == "down":
            raise PartnerDown(f"{self.name} unavailable")
        if mode == "timeout_first" and attempt == 1:
            self.paid.setdefault(reference, amount)
            raise PartnerTimeout(f"{self.name} timed out after accepting")
        if mode == "partial":
            filled = amount * 60 // 100
            self.paid[reference] = max(self.paid.get(reference, 0), filled)
            return self.paid[reference]
        self.paid.setdefault(reference, amount)
        return self.paid[reference]

    def statement(self) -> dict[str, int]:
        return dict(self.paid)


def modes(scenario: str) -> dict[str, str]:
    return {
        "ok": {"bankA": "ok", "bankB": "ok"},
        "timeout_then_ok": {"bankA": "timeout_first", "bankB": "ok"},
        "partial_fill": {"bankA": "partial", "bankB": "ok"},
        "primary_outage": {"bankA": "down", "bankB": "ok"},
        "total_outage": {"bankA": "down", "bankB": "down"},
    }[scenario]
