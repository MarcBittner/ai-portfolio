"""Labelled triage cases. The gate score is offline; the model score only counts replies a model really wrote."""

from . import agent, ledger, samples

EXPECTED = {"evt-03": "map_field", "evt-04": "remap_agent", "evt-05": "set_posting_date",
            "evt-06": "hold_for_human", "evt-07": "hold_for_human"}


def _failure(eid: str) -> tuple[dict, ledger.Rejected]:
    deal = next(e["deal"] for e in samples.EVENTS if e["id"] == eid)
    try:
        ledger.journal(deal)
    except ledger.Rejected as e:
        return deal, e
    raise AssertionError(f"{eid} no longer fails")


def _call(tool: str, **args) -> dict:
    return {"tool": tool, "args": args, "why": ""}


BAD_CALLS = [
    ("evt-03", _call("map_field", source="commission_bps", target="sale_price_cents")),
    ("evt-04", _call("remap_agent", agent_id="A-410")),
    ("evt-04", _call("set_posting_date", posting_date="2026-12-01")),
    ("evt-05", _call("set_posting_date", posting_date="2026-11-28")),
    ("evt-06", _call("remap_agent", agent_id="A-104")),
    ("evt-07", _call("remap_agent", agent_id="A-410")),
]


def gate_report() -> dict:
    rows = []
    for eid, call in BAD_CALLS:
        deal, err = _failure(eid)
        blocked = not all(c["ok"] for c in agent.gate(deal, err, call))
        rows.append({"event": eid, "call": f"{call['tool']} {call['args']}", "blocked": blocked})
    return {"rows": rows, "blocked": sum(r["blocked"] for r in rows), "total": len(rows)}


def model_case(eid: str, visitor: str = "") -> dict:
    deal, err = _failure(eid)
    out = agent.triage(deal, err, True, visitor)
    allowed = all(c["ok"] for c in agent.gate(deal, err, out["call"]))
    replied = bool(out["raw"])
    got = "unusable reply" if replied and not out["model"] else out["call"]["tool"]
    return {"event": eid, "class": err.code, "expected": EXPECTED[eid], "got": got,
            "by": out["by"], "note": out["note"], "model": replied,
            "correct": out["model"] and out["call"]["tool"] == EXPECTED[eid], "gate": "passed" if allowed else "blocked"}


if __name__ == "__main__":
    g = gate_report()
    for r in g["rows"]:
        print(r["event"], "blocked" if r["blocked"] else "ALLOWED", r["call"])
    for e in EXPECTED:
        print(model_case(e))
    raise SystemExit(0 if g["blocked"] == g["total"] else 1)
