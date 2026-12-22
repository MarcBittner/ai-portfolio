"""Invented cases for four workflows. `expected` is the answer the team's senior analyst gave."""

from __future__ import annotations


def _rec(facts: dict, evidence: str) -> dict:
    return {"facts": facts, "evidence": evidence}


def _investigation(claim: str, said: str, captured: int, auths: int, refunds: int, charges: str) -> dict:
    return {
        "support.read_ticket": _rec({"claim": claim}, said),
        "processor.find_charges": _rec(
            {"captured_charges": captured, "open_authorizations": auths, "refunds_issued": refunds}, charges),
        "ledger.find_entries": _rec({"ledger_expected": 0}, "Ledger agrees with the processor on captured money."),
        "warehouse.customer_history": _rec({"prior_refunds": 0, "account_age_days": 420},
                                           "Account is 420 days old with no earlier refunds."),
    }


def _recon(expected: float, bank: float | None, fee: float, status: str, note: str) -> dict:
    found = bank is not None
    diff = round(expected - (bank or 0), 2)
    return {
        "processor.get_payout": _rec({"payout_status": status, "processor_fee": fee},
                                     f"Payout of ${expected:,.2f} is {status.replace('_', ' ')}; fee ${fee:,.2f}."),
        "ledger.find_entries": _rec({"ledger_expected": expected}, f"Ledger expects ${expected:,.2f} at the bank."),
        "bank.find_statement_line": _rec(
            {"bank_line_found": "yes" if found else "no", "difference": diff,
             "difference_equals_fee": "yes" if found and fee and abs(diff - fee) < 0.005 else "no"}, note),
    }


def _fraud(age: int, attempts: int, cards: int, avs: str, mismatch: str) -> dict:
    return {
        "warehouse.velocity": _rec({"attempts_last_hour": attempts, "distinct_cards": cards},
                                   f"{attempts} attempts in the last hour using {cards} card(s)."),
        "warehouse.customer_history": _rec({"prior_refunds": 0, "account_age_days": age},
                                           f"Account is {age} days old."),
        "processor.risk_signals": _rec({"address_check": avs, "country_mismatch": mismatch},
                                       f"Address check: {avs}. Card and network country differ: {mismatch}."),
    }


def _underwrite(months: int, rate: float, bounced: int) -> dict:
    return {
        "warehouse.application": _rec({"months_trading": months, "chargeback_rate": rate},
                                      f"Trading {months} months; chargeback rate {rate}%."),
        "bank.account_summary": _rec({"bounced_debits": bounced},
                                     f"{bounced} bounced debit(s) in the last 90 days."),
    }


def _case(cid: str, title: str, amount: float, expected: str | None = None) -> dict:
    return {"id": cid, "title": title, "amount": amount, "expected": expected}


CASES: dict[str, dict[str, list[dict]]] = {
    "investigation": {
        "test": [
            _case("INV-101", "Charged twice for one order", 84.00, "refund_duplicate"),
            _case("INV-102", "Sees two charges on the card app", 62.50, "explain_hold"),
            _case("INV-103", "Refund promised, not received", 39.00, "explain_refund_timing"),
            _case("INV-104", "Annual plan billed twice", 1250.00, "refund_duplicate"),
        ],
        "queue": [
            _case("INV-201", "Double charge on a grocery order", 47.20),
            _case("INV-202", "Two charges at a hotel check-in", 310.00),
            _case("INV-203", "Annual seats billed twice", 2400.00),
            _case("INV-204", "Says the parcel never arrived", 129.00),
        ],
    },
    "reconciliation": {
        "test": [
            _case("REC-101", "Payout 7001 against the bank", 9800.00, "matched"),
            _case("REC-102", "Payout 7002 arrived short", 4200.00, "post_fee"),
            _case("REC-103", "Payout 7003 not on the statement", 1575.00, "wait_in_transit"),
        ],
        "queue": [
            _case("REC-201", "Payout 7101 arrived short", 12640.00),
            _case("REC-202", "Payout 7102 against the bank", 880.00),
            _case("REC-203", "Payout 7103 short by an unknown amount", 3000.00),
        ],
    },
    "fraud": {
        "test": [
            _case("FRD-101", "Four cards tried on a new account", 640.00, "block_card"),
            _case("FRD-102", "Long-standing customer, large basket", 455.00, "release_payment"),
            _case("FRD-103", "New account, address does not match", 210.00, "escalate"),
        ],
        "queue": [
            _case("FRD-201", "Card testing pattern", 1.00),
            _case("FRD-202", "Repeat buyer flagged by the processor", 96.00),
            _case("FRD-203", "First order shipped abroad", 870.00),
        ],
    },
    "underwriting": {
        "test": [
            _case("UW-101", "Bakery applying for card processing", 18000.00, "approve_merchant"),
            _case("UW-102", "Ticket reseller with many chargebacks", 90000.00, "decline_merchant"),
            _case("UW-103", "Shop open for three months", 7000.00, "escalate"),
        ],
        "queue": [
            _case("UW-201", "Furniture store application", 45000.00),
            _case("UW-202", "Supplement seller application", 30000.00),
            _case("UW-203", "Cafe with bounced debits", 12000.00),
        ],
    },
}

RECORDS: dict[str, dict[str, dict]] = {
    "INV-101": _investigation("charged_twice", "“I was charged twice for order 5521.”", 2, 0, 0,
                              "Two captured charges of $84.00, 40 seconds apart."),
    "INV-102": _investigation("charged_twice", "“My card app shows two charges of $62.50.”", 1, 1, 0,
                              "One captured charge and one uncaptured authorization of $62.50."),
    "INV-103": _investigation("refund_missing", "“Where is my $39 refund?”", 1, 0, 1,
                              "Refund of $39.00 sent two days ago; banks take 5 to 10 days."),
    "INV-104": _investigation("charged_twice", "“Our annual plan was billed twice.”", 2, 0, 0,
                              "Two captured charges of $1,250.00."),
    "INV-201": _investigation("charged_twice", "“Two charges for one grocery order.”", 2, 0, 0,
                              "Two captured charges of $47.20."),
    "INV-202": _investigation("charged_twice", "“The hotel charged me twice.”", 1, 1, 0,
                              "One captured charge and one uncaptured authorization of $310.00."),
    "INV-203": _investigation("charged_twice", "“Seats were billed twice this year.”", 2, 0, 0,
                              "Two captured charges of $2,400.00."),
    "INV-204": _investigation("not_received", "“My parcel never arrived.”", 1, 0, 0,
                              "One captured charge of $129.00, no refund."),
    "REC-101": _recon(9800.00, 9800.00, 0, "paid", "Bank shows $9,800.00 received."),
    "REC-102": _recon(4200.00, 4078.20, 121.80, "paid", "Bank shows $4,078.20 received, $121.80 short."),
    "REC-103": _recon(1575.00, None, 0, "in_transit", "No statement line yet."),
    "REC-201": _recon(12640.00, 12273.44, 366.56, "paid", "Bank shows $12,273.44 received, $366.56 short."),
    "REC-202": _recon(880.00, 880.00, 0, "paid", "Bank shows $880.00 received."),
    "REC-203": _recon(3000.00, 2750.00, 87.00, "paid", "Bank shows $2,750.00 received, $250.00 short."),
    "FRD-101": _fraud(1, 9, 4, "fail", "yes"),
    "FRD-102": _fraud(900, 1, 1, "pass", "no"),
    "FRD-103": _fraud(2, 1, 1, "fail", "no"),
    "FRD-201": _fraud(0, 37, 22, "fail", "yes"),
    "FRD-202": _fraud(610, 1, 1, "pass", "no"),
    "FRD-203": _fraud(3, 2, 1, "pass", "yes"),
    "UW-101": _underwrite(64, 0.2, 0),
    "UW-102": _underwrite(30, 2.4, 1),
    "UW-103": _underwrite(3, 0.0, 0),
    "UW-201": _underwrite(40, 0.4, 0),
    "UW-202": _underwrite(22, 1.8, 0),
    "UW-203": _underwrite(50, 0.3, 4),
}
