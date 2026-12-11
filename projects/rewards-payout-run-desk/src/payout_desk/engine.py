"""Rewards payout run: idempotent submission, bounded retries, double-entry ledger, reconciliation."""

import hashlib
import random

PROGRAM = "survey-rewards-2026-12"
RAILS = ("gift_card", "paypal", "bank_transfer")
COUNTRIES = ("US", "CA", "GB", "DE", "BR", "IN", "MX", "PH")
FLAKY_EVERY = 5
BAD_ACCOUNT_EVERY = 11


def recipients() -> list[dict]:
    rnd = random.Random(26)
    out = []
    for i in range(1, 25):
        out.append({"id": f"R{i:03d}", "cents": rnd.choice([2500, 5000, 7500, 10000, 25000]),
                    "rail": RAILS[i % 3], "country": COUNTRIES[i % len(COUNTRIES)], "kyc_ok": i % 8 != 0, "bad_account": i % BAD_ACCOUNT_EVERY == 0})
    return out


def idem_key(rid: str) -> str:
    return hashlib.sha256(f"{PROGRAM}:{rid}".encode()).hexdigest()[:10]


class Run:
    def __init__(self, flaky: bool = True, idempotent: bool = True):
        self.flaky = flaky
        self.idempotent = idempotent
        self.replays = 0
        self.payments: dict[str, dict] = {}
        self.ledger: list[dict] = []
        self.by_key: dict[str, str] = {}
        self.rail_calls = 0

    def post(self, pay: str, debit: str, credit: str, cents: int) -> None:
        self.ledger.append({"pay": pay, "debit": debit, "credit": credit, "cents": cents})

    def rail(self, p: dict, attempt: int) -> str:
        self.rail_calls += 1
        if p["bad_account"]:
            return "rejected"
        n = int(p["recipient"][1:])
        if self.flaky and n % FLAKY_EVERY == 0 and attempt == 1:
            return "timeout"
        return "settled"

    def submit(self, r: dict) -> dict:
        key = idem_key(r["id"])
        if self.idempotent and key in self.by_key:
            self.replays += 1
            return {**self.payments[self.by_key[key]], "replayed": True}
        pid = f"PAY-{len(self.payments) + 1:03d}"
        p = {"id": pid, "recipient": r["id"], "key": key, "cents": r["cents"], "rail": r["rail"], "country": r["country"],
             "bad_account": r["bad_account"], "attempts": 0, "status": "created"}
        self.payments[pid] = p
        self.by_key[key] = pid
        self.post(pid, "in_flight", "campaign_funding", p["cents"])
        for attempt in (1, 2, 3):
            p["attempts"] = attempt
            res = self.rail(p, attempt)
            if res == "timeout":
                continue
            p["status"] = res
            break
        else:
            p["status"] = "unknown"
        if p["status"] == "settled":
            self.post(pid, "paid_out", "in_flight", p["cents"])
        elif p["status"] == "rejected":
            self.post(pid, "campaign_funding", "in_flight", p["cents"])
        return {**p, "replayed": False}

    def balances(self) -> dict:
        bal: dict[str, int] = {}
        for e in self.ledger:
            bal[e["debit"]] = bal.get(e["debit"], 0) + e["cents"]
            bal[e["credit"]] = bal.get(e["credit"], 0) - e["cents"]
        return bal


def execute(double_submit: bool, flaky: bool, idempotent: bool = True) -> tuple[Run, dict]:
    run = Run(flaky, idempotent)
    held, results = [], []
    for r in recipients():
        if not r["kyc_ok"]:
            held.append(r["id"])
            continue
        results.append(run.submit(r))
        if double_submit:
            run.submit(r)
    bal = run.balances()
    total = sum(p["cents"] for p in run.payments.values() if p["status"] == "settled")
    summary = {"held": held, "paid": sum(p["status"] == "settled" for p in run.payments.values()),
               "rejected": sum(p["status"] == "rejected" for p in run.payments.values()),
               "retried": sum(p["attempts"] > 1 for p in run.payments.values()),
               "payments": len(run.payments), "rail_calls": run.rail_calls, "paid_cents": total,
               "funded_cents": -bal.get("campaign_funding", 0),
               "paid_out_cents": bal.get("paid_out", 0),
               "in_flight_cents": bal.get("in_flight", 0)}
    once = {}
    for p in run.payments.values():
        if p["status"] == "settled":
            once[p["recipient"]] = p["cents"]
    summary["replays_blocked"] = run.replays
    summary["double_paid_cents"] = total - sum(once.values())
    summary["ledger_ok"] = (summary["funded_cents"] == summary["paid_out_cents"] + summary["in_flight_cents"]
                            and summary["paid_out_cents"] == total)
    return run, summary


def bank_file(run: Run, kind: str) -> list[dict]:
    rows = [{"key": p["key"], "pay": p["id"], "cents": p["cents"]}
            for p in run.payments.values() if p["status"] == "settled"]
    if kind == "messy" and len(rows) >= 8:
        rows[1] = {**rows[1], "cents": rows[1]["cents"] // 2}
        rows.append(dict(rows[3]))
        rows.append({"key": "ffffffffff", "pay": "UNKNOWN", "cents": 25000})
        del rows[6]
    return rows


def reconcile(run: Run, rows: list[dict]) -> list[dict]:
    breaks, seen = [], {}
    for r in rows:
        seen.setdefault(r["key"], []).append(r)
    mine = {p["key"]: p for p in run.payments.values() if p["status"] == "settled"}
    for key, p in mine.items():
        got = seen.get(key, [])
        if not got:
            breaks.append({"type": "missing_at_bank", "pay": p["id"], "ours": p["cents"], "bank": 0})
        elif len(got) > 1:
            breaks.append({"type": "duplicate_at_bank", "pay": p["id"], "ours": p["cents"],
                           "bank": sum(g["cents"] for g in got)})
        elif got[0]["cents"] != p["cents"]:
            breaks.append({"type": "amount_mismatch", "pay": p["id"], "ours": p["cents"],
                           "bank": got[0]["cents"]})
    for key, got in seen.items():
        if key not in mine:
            breaks.append({"type": "unknown_at_bank", "pay": got[0]["pay"], "ours": 0,
                           "bank": sum(g["cents"] for g in got)})
    return breaks


def facts(breaks: list[dict], matched: int) -> str:
    if not breaks:
        return f"no breaks: all {matched} settled payments match the provider settlement file."
    parts = [f"{b['type'].replace('_', ' ').replace('bank', 'provider')} on {b['pay']} (ours {b['ours'] / 100:.2f}, "
             f"provider {b['bank'] / 100:.2f})" for b in breaks]
    return f"{len(breaks)} breaks out of {matched} settled payments: " + "; ".join(parts) + "."
