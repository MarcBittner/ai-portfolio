from datetime import date

from oneit.model import Workspace

MONDAY = date(2026, 1, 5)


def system(sid, side="B", function=None, **kw):
    base = {
        "id": sid, "name": sid.capitalize(), "side": side, "function": function or sid.split("-")[0], "annual_cost": 12_000,
        "contract_end": date(2026, 12, 31), "notice_days": 0, "term_months": 12, "seats": 10, "clinics": 3, "mfa": True,
        "patient_data": False, "baa": False, "move_hours": 40,
    }
    return base | kw


def workspace(*systems, keepers=True, **kw):
    """Every B system gets an A twin that survives, so only the B side is retired."""
    systems = list(systems)
    decisions = kw.pop("decisions", {})
    if keepers:
        for s in [s for s in systems if s["side"] == "B" and s["function"] not in decisions]:
            keep = f"keep-{s['id']}"
            systems.append(system(keep, "A", s["function"]))
            decisions[s["function"]] = keep
    base = {"as_of": MONDAY, "headcount": 20, "team_hours": 40, "minutes_per_person": 0, "spare_days": 0, "systems": systems, "decisions": decisions}
    return Workspace.model_validate(base | kw)
