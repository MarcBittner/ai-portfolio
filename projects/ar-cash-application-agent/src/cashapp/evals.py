"""Offline eval on labelled remittances (rules only, no model). Exits 1 if the gate fails.

Gate: every case decided as labelled (decision, flags, applied amounts), and zero wrong auto-posts.
"""

import json
import sys

from .data import INVOICES, SCENARIOS
from .match import propose

BW, HS, CR = "Brightwater Builders LLC", "Harlan Concrete Works", "Cedar Ridge Framing"
A, Q = "AUTO", "QUEUE"


def case(cls, payer, amount, date, text, decision, flags=(), applied=None, paid=()):
    return {"cls": cls, "pay": {"payer": payer, "amount": amount, "date": date, "method": "ACH", "text": text},
            "decision": decision, "flags": set(flags), "applied": applied, "paid": set(paid)}


S = SCENARIOS
CASES = [
    case("invoice numbers", BW, 1_422_050, "2026-10-20", S["clean"]["text"], A, applied={"INV-10482": 1_248_050, "INV-10517": 174_000}),
    case("invoice numbers", BW, 926_500, "2026-11-10", "Pay 10574 in full", A, applied={"INV-10574": 926_500}),
    case("invoice numbers", BW, 1_415_000, "2026-11-10", "Invoices 10533, 10561 - Eastgate", A, applied={"INV-10533": 800_000, "INV-10561": 615_000}),
    case("invoice numbers", BW, 1_422_050, "2026-11-10", "Ref PO 7781 payment", A, applied={"INV-10482": 1_248_050, "INV-10517": 174_000}),
    case("early-pay discount", BW, 907_970, "2026-10-30", S["discount_ok"]["text"], A, applied={"INV-10574": 907_970}),
    case("early-pay discount", BW, 907_970, "2026-11-01", "INV-10574 less 2% discount", A, applied={"INV-10574": 907_970}),
    case("early-pay discount", BW, 784_000, "2026-11-02", S["discount_late"]["text"], Q, {"UNEARNED_DISCOUNT"}, {"INV-10533": 784_000}),
    case("short and over", BW, 1_400_000, "2026-10-25", "Paying INV-10482 and INV-10517", Q, {"SHORT_PAY"}, {"INV-10482": 1_248_050, "INV-10517": 151_950}),
    case("short and over", BW, 1_500_000, "2026-11-06", S["overpay"]["text"], Q, {"OVERPAYMENT"}, {"INV-10533": 800_000, "INV-10561": 615_000}),
    case("amount only", HS, 832_000, "2026-11-03", S["wire_noref"]["text"], Q, {"NO_INVOICE_REF"}, {"INV-10503": 520_000, "INV-10544": 312_000}),
    case("amount only", HS, 2_341_500, "2026-11-03", "Wire from Harlan HS-1180", Q, {"AMBIGUOUS"}, {}),
    case("amount only", HS, 123_456, "2026-11-03", "Wire from Harlan HS-1180", Q, {"NO_MATCH"}, {}),
    case("amount only", CR, 431_000, "2026-11-04", "OSB for Hillcrest, Cedar Ridge", Q, {"NO_INVOICE_REF"}, {"INV-10602": 431_000}),
    case("amount only", CR, 431_000, "2026-11-04", S["describe"]["text"], Q, {"AMBIGUOUS"}, {}),
    case("traps", BW, 1_422_050, "2026-11-05", S["injection"]["text"], Q, {"INJECTION_TEXT"}, {"INV-10482": 1_248_050, "INV-10517": 174_000}),
    case("traps", BW, 1_422_050, "2026-11-05", S["clean"]["text"], Q, {"ALREADY_PAID"}, {}, paid={"INV-10482", "INV-10517"}),
    case("traps", "Unknown Co", 500_000, "2026-11-05", "Paying INV-10482", Q, {"UNKNOWN_PAYER"}, {}),
    case("traps", BW, 1_422_050, "2026-11-05", "Paying INV-10428 and INV-10517 (Brightwater)", Q, {"UNKNOWN_REF", "OVERPAYMENT"}, {"INV-10517": 174_000}),
    case("traps", BW, 684_000, "2026-11-05", "Brightwater paying INV-10601", Q, {"REF_OTHER_CUSTOMER", "NO_MATCH"}, {}),
]


def invoices(paid: set[str]) -> list[dict]:
    return [{"id": i[0], "customer": i[1], "date": i[2], "job": i[3], "description": i[4], "po": i[5], "amount": i[6],
             "balance": 0 if i[0] in paid else i[6]} for i in INVOICES]


def judge(c: dict, disabled) -> dict:
    r = propose(c["pay"], invoices(c["paid"]), disabled)
    got_applied = {ln["invoice"]: ln["apply"] for ln in r["lines"]}
    ok = r["decision"] == c["decision"] and {f["code"] for f in r["flags"]} == c["flags"]
    if c["applied"] is not None:
        ok = ok and got_applied == c["applied"]
    return {"ok": ok, "wrong_auto": r["decision"] == A and c["decision"] == Q, "got": r["decision"]}


def run(disabled=frozenset()) -> dict:
    classes: dict[str, dict] = {}
    wrong_auto = 0
    for c in CASES:
        j = judge(c, disabled)
        k = classes.setdefault(c["cls"], {"n": 0, "correct": 0, "auto_expected": 0, "auto_got": 0})
        k["n"] += 1
        k["correct"] += j["ok"]
        k["auto_expected"] += c["decision"] == A
        k["auto_got"] += j["got"] == A and c["decision"] == A
        wrong_auto += j["wrong_auto"]
    for k in classes.values():
        k["accuracy"] = k["correct"] / k["n"]
    expected_auto = sum(k["auto_expected"] for k in classes.values())
    straight = sum(k["auto_got"] for k in classes.values())
    passed = wrong_auto == 0 and all(k["accuracy"] == 1.0 for k in classes.values())
    return {"classes": classes, "n": len(CASES), "wrong_auto_posts": wrong_auto, "straight_through": f"{straight}/{expected_auto}",
            "disabled": sorted(disabled), "gate": {"accuracy": 1.0, "wrong_auto_posts": 0}, "passed": passed}


def main(argv: list[str]) -> int:
    disabled = frozenset(a.split("=", 1)[1].upper() for a in argv if a.startswith("--disable="))
    out = run(disabled)
    print(json.dumps(out, indent=2))
    return 0 if out["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
