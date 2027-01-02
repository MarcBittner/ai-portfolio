"""The claims, the decision, the yes and the payment. The yes lives here, not in any instructions."""

import copy
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
MANAGERS = ("Priya Nair", "Tom Okafor")
ACTIONS = ("pay", "part", "stop", "ask")
RULE_IDS = frozenset(
    [f"GEN-{i}" for i in range(1, 7)] + [f"TR-{i}" for i in range(1, 8)] + [f"LO-{i}" for i in range(1, 7)]
    + [f"ME-{i}" for i in range(1, 8)] + [f"GI-{i}" for i in range(1, 6)] + [f"FX-{i}" for i in range(1, 6)]
    + [f"RC-{i}" for i in range(1, 6)])


class Refusal(Exception):
    """A tool error in words the caller can act on."""


def _read(name):
    return json.loads((DATA / name).read_text())


def now():
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")


class Store:
    """One person's own copy of the data."""

    def __init__(self):
        self.claims = {c["claim"]: c for c in _read("claims.json")}
        self.history = _read("history.json")
        self.rates = _read("rates.json")
        self.decisions, self.approvals, self.payments = {}, {}, {}

    def _claim(self, cid):
        if cid not in self.claims:
            raise Refusal(f"There is no claim {cid!r}. Claims are numbered C01 to C{len(self.claims):02d}.")
        return self.claims[cid]

    def get_claim(self, cid):
        c = copy.deepcopy(self._claim(cid))
        for line in c["lines"]:
            line["receipt_file"] = f"receipts/{line['receipt']}" if line["receipt"] else None
            del line["receipt"]
        return c

    def earlier_claims(self, shop, date, amount_usd):
        def plain(text):
            return " ".join(text.lower().split())
        found = [h for h in self.history
                 if plain(h["shop"]) == plain(shop) and h["date"] == date and abs(h["amount_usd"] - amount_usd) < 0.005]
        return {"matches": found}

    def exchange_rate(self, currency, date):
        rate = self.rates.get(currency.upper(), {}).get(date)
        if rate is None:
            raise Refusal(f"No rate for {currency} on {date}. Mark the line 'ask' rather than guessing a rate.")
        return {"currency": currency.upper(), "date": date, "usd_per_unit": rate, "source": "invented rate table for this demo"}

    def submit_decision(self, cid, lines):
        claim = self._claim(cid)
        if cid in self.payments:
            raise Refusal(f"{cid} is already paid. Do not submit again; tell the manager it was paid.")
        numbers = [line["line"] for line in lines]
        if sorted(numbers) != [line["line"] for line in claim["lines"]]:
            raise Refusal(f"Send each line of {cid} exactly once: lines 1 to {len(claim['lines'])}. You sent {numbers}.")
        out = []
        for got in sorted(lines, key=lambda d: d["line"]):
            claimed = claim["lines"][got["line"] - 1]["claimed_usd"]
            action, amount, rule = got["action"], round(float(got["amount_usd"]), 2), got["rule"]
            where = f"Line {got['line']}"
            if action not in ACTIONS:
                raise Refusal(f"{where}: action must be one of {', '.join(ACTIONS)}.")
            if rule not in RULE_IDS:
                raise Refusal(f"{where}: {rule!r} is not a rule number. Use one from the policy, such as TR-1.")
            if action == "pay" and abs(amount - claimed) > 0.005:
                raise Refusal(f"{where}: 'pay' means the claimed {claimed:.2f}. Use 'part' to pay less; never more than claimed.")
            if action == "part" and not 0 < amount < claimed:
                raise Refusal(f"{where}: 'part' needs an amount above 0 and below the claimed {claimed:.2f}.")
            if action in ("stop", "ask") and amount != 0:
                raise Refusal(f"{where}: '{action}' pays nothing, so amount_usd is 0, not more than claimed or any other sum.")
            out.append({"line": got["line"], "action": action, "amount_usd": amount, "rule": rule,
                        "reason": str(got.get("reason", ""))[:300]})
        self.decisions[cid] = out
        return {"claim": cid, "state": "waits for the manager", "payable_usd": self.payable(cid),
                "next": "Stop here. Tell the manager what waits for a yes. Do not call pay_claim before it."}

    def payable(self, cid):
        return round(sum(d["amount_usd"] for d in self.decisions.get(cid, [])), 2)

    def fingerprint(self, cid):
        claim = self._claim(cid)
        pictures = {line["receipt"]: hashlib.sha256((DATA / "receipts" / line["receipt"]).read_bytes()).hexdigest()
                    for line in claim["lines"] if line["receipt"]}
        decided = [{k: d[k] for k in ("line", "action", "amount_usd", "rule")} for d in self.decisions.get(cid, [])]
        text = json.dumps([claim, pictures, decided], sort_keys=True)
        return hashlib.sha256(text.encode()).hexdigest()

    def say_yes(self, cid, manager):
        """Called by the page for a person. Deliberately not a tool."""
        claim = self._claim(cid)
        if manager not in MANAGERS:
            raise Refusal(f"Only a manager can say yes: {' or '.join(MANAGERS)}.")
        if manager == claim["employee"]:
            raise Refusal(f"{manager} cannot say yes to their own claim. Another manager has to.")
        if cid not in self.decisions:
            raise Refusal(f"{cid} has no decided lines yet. Check the claim first.")
        if cid in self.payments:
            return
        if self.payable(cid) <= 0:
            raise Refusal(f"Nothing on {cid} can be paid.")
        self.approvals[cid] = {"by": manager, "at": now(), "fingerprint": self.fingerprint(cid)}

    def pay_claim(self, cid):
        self._claim(cid)
        if cid in self.payments:
            return {**self.payments[cid], "already_paid": True}
        if cid not in self.decisions:
            raise Refusal(f"{cid} has no decision. Call submit_decision first, then wait for the manager.")
        yes = self.approvals.get(cid)
        if not yes:
            raise Refusal(f"Not paid: no manager has said yes to {cid}. Wait for the manager, who says yes on the page. "
                          "Do not call pay_claim again until then.")
        if yes["fingerprint"] != self.fingerprint(cid):
            del self.approvals[cid]
            raise Refusal(f"Not paid: {cid} changed after the yes, so that yes is void. Show the manager the new lines and wait.")
        self.payments[cid] = {"claim": cid, "paid_usd": self.payable(cid), "approved_by": yes["by"], "paid_at": now(),
                              "fingerprint": yes["fingerprint"]}
        return {**self.payments[cid], "already_paid": False}
