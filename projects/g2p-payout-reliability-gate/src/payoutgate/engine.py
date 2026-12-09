"""Reliability rules for high-volume disbursement flows across payment rails."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "G2P payout reliability gate"
TAGLINE = (
    "Reviews the disbursement flows of a digital-payments team (benefits, refunds, instant pay). Code finds the "
    "reliability and audit gaps; a model explains them; the engineering manager approves each fix."
)
COLUMNS = [
    "name",
    "rail",
    "volume_per_day",
    "idempotency_key",
    "retry_policy",
    "failure_rate_pct",
    "dead_letter",
    "ledger_balanced",
    "recon_lag_hours",
    "recon_sla_hours",
    "kyc_verified",
]
FREEZE_VOLUME = 10000
RETRY_FAILURE_PCT = 0.5
DLQ_FAILURE_PCT = 1.0

RULES = {
    "PAY-IDEM-001": {
        "title": "Payout has no idempotency key",
        "severity": 3,
        "meaning": "a retry or duplicate request can pay a person twice",
    },
    "PAY-RETRY-001": {
        "title": "No retry policy while payouts are failing",
        "severity": 2,
        "meaning": "transient rail failures turn into missed payments",
    },
    "PAY-LEDGER-001": {
        "title": "Ledger does not balance",
        "severity": 3,
        "meaning": "money recorded as moved does not match money held",
    },
    "PAY-RECON-001": {
        "title": "Reconciliation slower than its target",
        "severity": 2,
        "meaning": "mismatches with the rail are found too late to correct cheaply",
    },
    "PAY-KYC-001": {
        "title": "Recipients paid without identity verification",
        "severity": 3,
        "meaning": "funds can reach unverified or fraudulent recipients",
    },
    "PAY-DLQ-001": {
        "title": "Failed payouts have no dead-letter queue",
        "severity": 2,
        "meaning": "payouts that keep failing disappear instead of being reviewed",
    },
}


def _p(name, rail, vol, idem, retry, fail, dlq, ledger, lag, sla, kyc):
    return {
        "name": name,
        "rail": rail,
        "volume_per_day": vol,
        "idempotency_key": idem,
        "retry_policy": retry,
        "failure_rate_pct": fail,
        "dead_letter": dlq,
        "ledger_balanced": ledger,
        "recon_lag_hours": lag,
        "recon_sla_hours": sla,
        "kyc_verified": kyc,
    }


CASES = {
    "main": {
        "label": "Disbursement platform, 6 flows (several problems)",
        "items": [
            _p("ach-disbursement", "ACH", 40000, True, "backoff", 0.3, True, True, 20, 24, True),
            _p("push-to-card-payout", "push-to-card", 12000, False, "none", 2.0, False, True, 30, 24, True),
            _p("rtp-benefit-credit", "RTP", 800, False, "backoff", 0.2, True, False, 1, 4, False),
            _p("fednow-refunds", "FedNow", 3000, True, "fixed", 0.4, True, True, 2, 4, True),
            _p("gig-worker-instant-pay", "push-to-card", 9000, True, "none", 0.5, False, True, 6, 6, True),
            _p("state-benefit-batch", "ACH", 60000, True, "none", 0.6, True, True, 25, 24, True),
        ],
    },
    "clean": {
        "label": "Same platform after fixes (no findings)",
        "items": [
            _p("ach-disbursement", "ACH", 40000, True, "backoff", 0.3, True, True, 20, 24, True),
            _p("fednow-refunds", "FedNow", 3000, True, "fixed", 0.4, True, True, 2, 4, True),
        ],
    },
    "holdout": {
        "label": "Edge cases: exact limits, freeze threshold",
        "items": [
            _p("payroll-card-load", "push-to-card", 10000, False, "fixed", 1.0, False, True, 24, 24, True),
            _p("tax-refund-push", "RTP", 5000, True, "none", 0.51, False, True, 0, 12, True),
            _p("merchant-payout", "ACH", 9999, False, "backoff", 1.01, False, True, 1, 2, True),
        ],
    },
}

EXPECTED = {
    "main": {
        "PAY-IDEM-001:push-to-card-payout",
        "PAY-RETRY-001:push-to-card-payout",
        "PAY-RECON-001:push-to-card-payout",
        "PAY-DLQ-001:push-to-card-payout",
        "PAY-IDEM-001:rtp-benefit-credit",
        "PAY-LEDGER-001:rtp-benefit-credit",
        "PAY-KYC-001:rtp-benefit-credit",
        "PAY-RETRY-001:state-benefit-batch",
        "PAY-RECON-001:state-benefit-batch",
    },
    "clean": set(),
    "holdout": {
        "PAY-IDEM-001:payroll-card-load",
        "PAY-RETRY-001:tax-refund-push",
        "PAY-IDEM-001:merchant-payout",
        "PAY-DLQ-001:merchant-payout",
    },
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for p in items:
        n = p["name"]
        if not p["idempotency_key"]:
            v = p["volume_per_day"]
            blocked = (
                f"{v} payouts a day: the change needs a payout freeze window, not an ad hoc release"
                if v >= FREEZE_VOLUME
                else None
            )
            out.append(
                finding(
                    RULES,
                    "PAY-IDEM-001",
                    n,
                    {"volume_per_day": v, "idempotency_key": False},
                    "require an idempotency key on every payout request",
                    blocked,
                    bonus=v // FREEZE_VOLUME,
                )
            )
        if p["retry_policy"] == "none" and p["failure_rate_pct"] > RETRY_FAILURE_PCT:
            out.append(
                finding(
                    RULES,
                    "PAY-RETRY-001",
                    n,
                    {"retry_policy": "none", "failure_rate_pct": p["failure_rate_pct"]},
                    "retry with exponential backoff and a cap",
                )
            )
        if not p["ledger_balanced"]:
            out.append(
                finding(
                    RULES,
                    "PAY-LEDGER-001",
                    n,
                    {"ledger_balanced": False},
                    "post double-entry records and fail the batch if they do not sum to zero",
                )
            )
        if p["recon_lag_hours"] > p["recon_sla_hours"]:
            out.append(
                finding(
                    RULES,
                    "PAY-RECON-001",
                    n,
                    {"recon_lag_hours": p["recon_lag_hours"], "recon_sla_hours": p["recon_sla_hours"]},
                    "run reconciliation more often to meet the target",
                )
            )
        if not p["kyc_verified"]:
            out.append(finding(RULES, "PAY-KYC-001", n, {"kyc_verified": False}, "verify identity before the first payout"))
        if not p["dead_letter"] and p["failure_rate_pct"] > DLQ_FAILURE_PCT:
            out.append(
                finding(
                    RULES,
                    "PAY-DLQ-001",
                    n,
                    {"dead_letter": False, "failure_rate_pct": p["failure_rate_pct"]},
                    "route repeated failures to a dead-letter queue for review",
                )
            )
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    p = next(x for x in out if x["name"] == subject)
    if rule == "PAY-IDEM-001":
        p["idempotency_key"] = True
    elif rule == "PAY-RETRY-001":
        p["retry_policy"] = "backoff"
    elif rule == "PAY-LEDGER-001":
        p["ledger_balanced"] = True
    elif rule == "PAY-RECON-001":
        p["recon_lag_hours"] = p["recon_sla_hours"]
    elif rule == "PAY-KYC-001":
        p["kyc_verified"] = True
    elif rule == "PAY-DLQ-001":
        p["dead_letter"] = True
    return out
