"""Stand-ins for the client's order and refund APIs, including the ways they misbehave."""
from .data import Ticket


class CustomerSystems:
    def __init__(self, fail_always: bool = False):
        self.fail_always = fail_always
        self.ledger: list[dict] = []
        self.calls = 0

    def get_order(self, ticket: Ticket) -> dict | None:
        if ticket.cents is None:
            return None
        order = {"order_id": f"O-{ticket.id[2:]}", "days_since_purchase": ticket.days, "channel": ticket.channel}
        # App store orders nest the amount, web orders do not.
        if ticket.channel == "app store":
            order["charge"] = {"amount_cents": ticket.cents}
        else:
            order["amount_cents"] = ticket.cents
        return order

    def create_refund(self, order_id: str, cents: int, key: str | None, fault: str | None) -> dict:
        self.calls += 1
        if self.fail_always:
            raise TimeoutError
        if self.calls == 1 and fault == "timeout_before_commit":
            raise TimeoutError
        existing = next((r for r in self.ledger if key and r["key"] == key), None)
        if existing:
            return existing
        refund = {"order_id": order_id, "cents": cents, "key": key}
        self.ledger.append(refund)
        if self.calls == 1 and fault == "timeout_after_commit":
            raise TimeoutError
        return refund
