from __future__ import annotations

import secrets
from collections import OrderedDict
from typing import Any

from . import identity
from .ledger import Ledger
from .policy import Policy

MAX_SESSIONS = 200
SEED = [
    ("procure-01", "northwind-freight", 185000, "pallet shipment 8790"),
    ("procure-01", "harbor-supplies", 42000, "toner"),
    ("procure-01", "cobalt-cloud", 230000, "staging environment"),
    ("procure-01", "northwind-freight", 70000, "returns freight"),
    ("legal-02", "lumen-legal", 290000, "contract review"),
    ("procure-01", "cobalt-cloud", 620000, "reserved capacity"),
    ("ops-03", "cobalt-cloud", 30000, "monitoring add-on"),
]


def make_intent(agent_id: str, counterparty: str, amount_cents: int, memo: str, ts: str) -> dict[str, Any]:
    return {"agent_id": agent_id, "counterparty": counterparty, "amount_cents": amount_cents, "currency": "USDC",
            "memo": memo, "ts": ts, "nonce": secrets.token_hex(4)}


class Session:
    def __init__(self) -> None:
        self.ledger = Ledger()
        self.draft: Policy | None = None
        for agent, cp, cents, memo in SEED:
            i = make_intent(agent, cp, cents, memo, self.ledger.clock())
            self.ledger.submit(i, identity.sign(i))


class Sessions:
    def __init__(self) -> None:
        self._s: OrderedDict[str, Session] = OrderedDict()

    def get(self, sid: str) -> Session:
        sid = (sid or "anon")[:64]
        if sid not in self._s:
            self._s[sid] = Session()
            while len(self._s) > MAX_SESSIONS:
                self._s.popitem(last=False)
        self._s.move_to_end(sid)
        return self._s[sid]

    def reset(self, sid: str) -> Session:
        self._s.pop((sid or "anon")[:64], None)
        return self.get(sid)

