"""The month as a whole: attainment, the credit it earns, and what the claim rests on."""
from collections import defaultdict
from dataclasses import asdict
from datetime import timedelta

from .clock import Ruling, rule
from .contract import CLAUSES, SEVERITIES, Contract
from .records import Case, Event

MET = {"agreed_met", "in_their_favour"}


def by_case(events: list[Event]) -> dict[str, list[Event]]:
    logs = defaultdict(list)
    for e in events:
        logs[e.case].append(e)
    return logs


def rulings(contract: Contract, cases: dict[str, Case], events: list[Event]) -> list[Ruling]:
    logs = by_case(events)
    return [rule(c, logs[c.id], contract) for c in cases.values()]


def _percent(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def review(contract: Contract, cases: dict[str, Case], events: list[Event], ruled: list[Ruling] | None = None) -> dict:
    ruled = ruled if ruled is not None else rulings(contract, cases, events)
    logs = by_case(events)

    def met(r: Ruling) -> bool:
        return cases[r.id].reported_met if r.outcome == "cannot_prove" else r.outcome in MET

    levels, ours, theirs = [], 0.0, 0.0
    for s in SEVERITIES:
        group = [r for r in ruled if r.severity == s]
        if not group:
            continue
        level = contract.severities[s]
        n, by_contract, by_report = len(group), sum(met(r) for r in group), sum(cases[r.id].reported_met for r in group)
        owed = by_contract * 100 < level.target_percent * n
        ours += level.credit_percent if owed else 0
        theirs += level.credit_percent if by_report * 100 < level.target_percent * n else 0
        levels.append({"severity": s, "cases": n, "reported_percent": _percent(by_report, n),
                       "contract_percent": _percent(by_contract, n), "target_percent": level.target_percent,
                       "credit_percent": level.credit_percent if owed else 0})
    ours, theirs = min(ours, contract.credit_cap_percent), min(theirs, contract.credit_cap_percent)
    extra = max(0.0, ours - theirs)

    count = {o: sum(r.outcome == o for r in ruled)
             for o in ("contest", "in_their_favour", "cannot_prove", "agreed_missed", "agreed_met")}
    n, by_report, by_contract = len(ruled), sum(c.reported_met for c in cases.values()), sum(met(r) for r in ruled)
    order = {"contest": 0, "in_their_favour": 1, "cannot_prove": 2, "agreed_missed": 3, "agreed_met": 4}
    ranked = sorted(ruled, key=lambda r: (order[r.outcome], r.notice is None, not r.incident, -r.over_minutes, r.id))
    return {
        "totals": {
            "cases": n, "reported_met": by_report, "contract_met": by_contract,
            "reported_percent": _percent(by_report, n), "contract_percent": _percent(by_contract, n), **count,
            "credit": round(contract.monthly_fee * extra / 100, 2), "credit_percent": extra,
            "credit_already_reported": round(contract.monthly_fee * theirs / 100, 2), "currency": contract.currency,
            "claim_by": (contract.report_received + timedelta(days=contract.claim_within_days)).isoformat(),
            "for_legal": [r.id for r in ranked if r.notice],
        },
        "levels": levels,
        "clauses": {k: [r.id for r in ruled if k in r.rests_on] for k in CLAUSES},
        "cases": [{**asdict(r), "reported": {"triage": cases[r.id].reported_triage,
                                             "escalate": cases[r.id].reported_escalate,
                                             "met": cases[r.id].reported_met},
                   "asset": cases[r.id].asset, "data": cases[r.id].data,
                   "events": [{**asdict(e), "time": e.time.isoformat()}
                              for e in sorted(logs[r.id], key=lambda e: e.time)]} for r in ranked],
    }
