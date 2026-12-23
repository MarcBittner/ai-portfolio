"""Replay past work through a prototype, then turn the result into a call and a yearly figure."""

from functools import cache

from . import cases, prototypes

HOURLY_COST = 38
UPKEEP_PER_MONTH = 150
MIN_AGREEMENT = 0.9
MIN_YEARLY_NET = 5000

WORKFLOWS = {
    "leads": {
        "name": "Answer and route new service enquiries", "who": "Front office", "per_month": 600,
        "minutes_by_hand": 6.0, "minutes_to_check": 0.5, "cases": cases.LEADS, "run": prototypes.lead_route,
        "harm": "urgent call not booked today", "allowed": ["book_today", "quote_visit", "nurture", "not_ours"],
        "ask": "Route a heating and cooling enquiry.", "many": False,
    },
    "quotes": {
        "name": "Turn technician visit notes into invoice lines", "who": "Technicians and billing",
        "per_month": 420, "minutes_by_hand": 12.0, "minutes_to_check": 2.0, "cases": cases.QUOTES,
        "run": prototypes.quote_lines, "harm": "customer billed for work not done",
        "allowed": sorted(prototypes.PARTS_FIRST), "ask": "List the billable work actually done.", "many": True,
    },
    "credits": {
        "name": "Code supplier credit memos", "who": "Bookkeeper", "per_month": 14, "minutes_by_hand": 6.0,
        "minutes_to_check": 3.0, "cases": cases.CREDITS, "run": prototypes.credit_code,
        "harm": "money posted to the wrong account",
        "allowed": ["warranty_recovery", "vendor_rebate", "inventory_return", "price_correction"],
        "ask": "Choose the ledger account for a supplier credit.", "many": False,
    },
}


def is_harmful(key: str, got, want) -> bool:
    if key == "leads":
        return want == "book_today" and got != want
    if key == "quotes":
        return bool(set(got) - set(want))
    return got != want


def yearly_net(flow: dict, coverage: float) -> int:
    minutes = flow["per_month"] * coverage * (flow["minutes_by_hand"] - flow["minutes_to_check"])
    return round((minutes / 60 * HOURLY_COST - UPKEEP_PER_MONTH) * 12)


@cache
def _model_replay(key: str) -> tuple:
    flow = WORKFLOWS[key]
    return tuple(prototypes.model_answer(flow["ask"], text, flow["allowed"], flow["many"])
                 for text, _ in flow["cases"])


def replay(key: str, version: str, threshold: float) -> dict:
    flow = WORKFLOWS[key]
    if version == "model":
        outputs = _model_replay(key)
    else:
        outputs = [flow["run"](text, version) for text, _ in flow["cases"]]
    rows = []
    for (text, want), (got, confidence) in zip(flow["cases"], outputs):
        if isinstance(want, list):
            want = sorted(want)
        if confidence < threshold:
            outcome = "person"
        elif got == want:
            outcome = "agrees"
        else:
            outcome = "harmful" if is_harmful(key, got, want) else "wrong"
        rows.append({"text": text, "staff": want, "prototype": got, "confidence": confidence, "outcome": outcome})
    done = [r for r in rows if r["outcome"] != "person"]
    harmful = sum(r["outcome"] == "harmful" for r in rows)
    coverage = len(done) / len(rows)
    agreement = sum(r["outcome"] == "agrees" for r in done) / len(done) if done else 0.0
    net = yearly_net(flow, coverage)
    best_case = yearly_net(flow, 1.0)
    if best_case < MIN_YEARLY_NET:
        call, why = "Not worth automating", (f"Even if it were never wrong it would {'lose' if best_case < 0 else 'net only'} "
                     f"${abs(best_case):,} a year.")
    elif harmful:
        call, why = "Rework", f"{harmful} case(s) would have caused harm: {flow['harm']}."
    elif agreement < MIN_AGREEMENT:
        call, why = "Rework", f"It agrees with staff on {agreement:.0%} of what it handles; the bar is 90%."
    elif net < MIN_YEARLY_NET:
        call, why = "Rework", "It hands too much back to people to pay for itself."
    else:
        call, why = "Ship", "No harmful case, agreement is over the bar and it pays for itself."
    return {
        "key": key, "name": flow["name"], "who": flow["who"], "harm": flow["harm"], "version": version,
        "threshold": threshold, "cases": len(rows), "handled": len(done), "coverage": coverage,
        "agreement": agreement, "harmful": harmful, "yearly_net": net, "call": call, "why": why, "rows": rows,
    }


def rollout(key: str, result: dict) -> dict:
    flow = WORKFLOWS[key]
    teams = []
    offered = used = minutes = 0.0
    for team, weeks in cases.ROLLOUT[key].items():
        series = [round((unchanged + edited) / total, 2) for total, unchanged, edited, _ in weeks]
        total, unchanged, edited, _ = weeks[-1]
        offered += total
        used += unchanged + edited
        # An edited draft saves half as much as one sent unchanged.
        minutes += (unchanged + edited / 2) * (flow["minutes_by_hand"] - flow["minutes_to_check"])
        stalled = series[-1] < 0.6
        teams.append({"team": team, "weekly_use": series, "stalled": stalled,
                      "next_step": "Sit with this team: drafts are being thrown away."
                      if stalled else "Hand over to the team lead."})
    real_share = minutes / (offered * (flow["minutes_by_hand"] - flow["minutes_to_check"]))
    measured = yearly_net(flow, result["coverage"] * real_share)
    note = (f"{flow['name']}: pilot planned ${result['yearly_net']:,} a year net. Week 6 use supports "
            f"${measured:,}. {used / offered:.0%} of drafts were used.")
    lagging = [t["team"] for t in teams if t["stalled"]]
    if lagging:
        note += f" Not adopted yet by: {', '.join(lagging)}."
    return {"teams": teams, "planned": result["yearly_net"], "measured": measured, "board_note": note}
