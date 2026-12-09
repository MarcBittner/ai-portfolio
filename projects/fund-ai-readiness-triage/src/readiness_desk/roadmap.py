"""30/60/90-day plan and the note to the managing partner, computed from the triage."""

from readiness_desk.assess import CONTROLS


def build(cases: list[dict]) -> dict:
    pilots = sorted((c for c in cases if c["lane"].startswith("PILOT")),
                    key=lambda c: -(c["hours_saved_year"] or 0))
    later = sorted((c for c in cases if c["lane"] == "CONTROLS_FIRST"),
                   key=lambda c: (len(c["control_ids"]), -(c["hours_saved_year"] or 0)))
    needed = [CONTROLS[k][1] for k in CONTROLS if any(k in c["control_ids"] for c in later)]
    ids = lambda cs: [f"{c['id']} {c['title']}" for c in cs]  # noqa: E731
    ask = [c for c in cases if c["lane"] == "ASK_FIRST"]
    return {
        "days_30": needed + [f"Confirm what {c['id']} would do by itself" for c in ask] + ids(pilots[:2]),
        "to_confirm": len(ask),
        "days_60": ids(pilots[2:]) + ids(later[:1]),
        "days_90": ids(later[1:]),
        "not_now": ids([c for c in cases if c["lane"] == "NOT_NOW"]),
        "pilots": len(pilots),
        "waiting": len(later),
        "refused": sum(c["lane"] == "NOT_NOW" for c in cases),
        "controls": len(needed),
        "hours": sum(c["hours_saved_year"] or 0 for c in pilots),
    }


def rules_memo(plan: dict, stage: str) -> str:
    return (
        f"Readiness: {stage}. Use cases to pilot now: {plan['pilots']}. "
        f"Waiting on missing controls ({plan['controls']} to put in place): {plan['waiting']}. "
        f"To confirm with the requester: {plan['to_confirm']}. Refused: {plan['refused']}. "
        f"The pilots are estimated at {plan['hours']} hours saved a year; "
        "that is an assumption to measure, not a result."
    )
