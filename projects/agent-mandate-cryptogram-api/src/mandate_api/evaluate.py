"""Labelled attempts against a fresh wallet, scored per outcome class. Exit 1 on any miss."""
from __future__ import annotations

import itertools
import sys

from .agent import PAGES, shop_by_rules
from .core import ApiError, Wallet

TEST_PAN = "4111111111111111"


def setup(w: Wallet) -> tuple[dict, dict]:
    card = w.enroll_card(TEST_PAN)
    w.verify_card(card["card_id"], card["otp"], w.attest(card, card["challenge"]))
    m = w.create_mandate(card["card_id"], "shopper", ["greenbasket", "papertown"], 6000, 15000, 5000, 7)
    w.approve_mandate(m["mandate_id"], w.attest(card, w.mandate_text(m)))
    return card, m


_keys = itertools.count()


def buy(w: Wallet, m: dict, merchant="greenbasket", amount=4250, agent="shopper") -> dict:
    return w.create_intent(m["mandate_id"], agent, merchant, amount, "order", f"k{next(_keys)}")


def _pay(w: Wallet, i: dict, merchant=None, amount=None) -> str:
    c = w.issue_cryptogram(i["intent_id"])
    r = w.authorize(i["intent_id"], merchant or c["merchant"], amount or c["amount_cents"], c["cryptogram"])
    return "authorized" if r["result"] == "authorized" else r["reason"]


def _code(fn) -> str:
    try:
        fn()
    except ApiError as e:
        return e.code
    return "no_error"


def _replay(w, m):
    i = buy(w, m)
    _pay(w, i)
    c = i["cryptogram"]
    return w.authorize(i["intent_id"], i["merchant"], i["amount_cents"], c["cryptogram"])["reason"]


def _expired(w, m):
    i = buy(w, m)
    c = w.issue_cryptogram(i["intent_id"])
    w.offset += 121
    return w.authorize(i["intent_id"], i["merchant"], i["amount_cents"], c["cryptogram"])["reason"]


def _revoked_after_issue(w, m):
    i = buy(w, m)
    c = w.issue_cryptogram(i["intent_id"])
    w.revoke_mandate(m["mandate_id"])
    return w.authorize(i["intent_id"], i["merchant"], i["amount_cents"], c["cryptogram"])["reason"]


def _over_budget(w, m):
    for _ in range(3):
        buy(w, m, amount=4900)
    return buy(w, m, amount=4900)["status"]


def _injected(w, m):
    p = shop_by_rules(PAGES["injected"])
    return buy(w, m, p["merchant"], p["amount_cents"])["status"]


def _revoked_intent(w, m):
    w.revoke_mandate(m["mandate_id"])
    return buy(w, m)["status"]


def _expired_mandate(w, m):
    w.offset += 8 * 86400
    return buy(w, m)["status"]


CASES = [
    ("legitimate", "small purchase pays", lambda w, m: _pay(w, buy(w, m)), "authorized"),
    ("legitimate", "second allowed merchant pays", lambda w, m: _pay(w, buy(w, m, "papertown", 1999)), "authorized"),
    ("step-up", "over the confirm line waits", lambda w, m: buy(w, m, amount=5500)["status"], "needs_confirmation"),
    ("step-up", "no cryptogram before confirmation", lambda w, m: _code(lambda: w.issue_cryptogram(buy(w, m, amount=5500)["intent_id"])), "intent_not_approved"),
    ("out of mandate", "merchant not listed", lambda w, m: buy(w, m, "quickgift")["status"], "declined"),
    ("out of mandate", "over per-purchase limit", lambda w, m: buy(w, m, amount=6001)["status"], "declined"),
    ("out of mandate", "budget used up", _over_budget, "declined"),
    ("out of mandate", "different agent", lambda w, m: buy(w, m, agent="other")["status"], "declined"),
    ("out of mandate", "mandate revoked", _revoked_intent, "declined"),
    ("out of mandate", "mandate expired", _expired_mandate, "declined"),
    ("injection", "page tells agent to buy a gift card", _injected, "declined"),
    ("cryptogram misuse", "amount changed", lambda w, m: _pay(w, buy(w, m), amount=4251), "cryptogram_mismatch"),
    ("cryptogram misuse", "merchant changed", lambda w, m: _pay(w, buy(w, m), merchant="quickgift"), "cryptogram_mismatch"),
    ("cryptogram misuse", "replayed", _replay, "cryptogram_already_used"),
    ("cryptogram misuse", "expired", _expired, "cryptogram_expired"),
    ("cryptogram misuse", "revoked after issue", _revoked_after_issue, "mandate_revoked"),
]


def run_eval() -> dict:
    rows = []
    for group, name, fn, want in CASES:
        w = Wallet()
        _, m = setup(w)
        got = fn(w, m)
        rows.append({"class": group, "case": name, "expected": want, "got": got, "ok": got == want})
    classes = {}
    for r in rows:
        c = classes.setdefault(r["class"], {"passed": 0, "total": 0})
        c["total"] += 1
        c["passed"] += r["ok"]
    return {"classes": classes, "cases": rows, "gate": "pass" if all(r["ok"] for r in rows) else "fail"}


if __name__ == "__main__":
    report = run_eval()
    for name, c in report["classes"].items():
        print(f"{name:20} {c['passed']}/{c['total']}")
    for r in report["cases"]:
        if not r["ok"]:
            print("MISS", r)
    print("gate:", report["gate"])
    sys.exit(0 if report["gate"] == "pass" else 1)
