import os
import threading
from pathlib import Path

import duckdb

TEAMS = 2
_lock = threading.Lock()


def db_path() -> str:
    return os.environ.get("DESK_DB", str(Path(__file__).resolve().parents[2] / "dbt" / "warehouse.duckdb"))


def _rows(con, sql, *args):
    cur = con.execute(sql, list(args))
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def roadmap(decisions: list[dict]) -> list[dict]:
    """Place funded work by quarter: after its dependency, with at most TEAMS running at once."""
    funded = sorted((d for d in decisions if d["decision"] == "Fund"), key=lambda d: (bool(d["depends_on"]), -d["npv_k"]))
    busy: dict[int, int] = {}
    end: dict[str, int] = {}
    out = []
    for d in funded:
        start = end.get(d["depends_on"], 0) + 1
        while any(busy.get(q, 0) >= TEAMS for q in range(start, start + d["quarters"])):
            start += 1
        for q in range(start, start + d["quarters"]):
            busy[q] = busy.get(q, 0) + 1
        end[d["id"]] = start + d["quarters"] - 1
        out.append({"id": d["id"], "name": d["name"], "start": start, "end": end[d["id"]]})
    return out


def evaluate(budget_k: int, confidence: int, bar: int) -> dict:
    """Run the dbt views under one scenario, then roll back so visitors never see each other's inputs."""
    with _lock:
        con = duckdb.connect(db_path())
        try:
            con.execute("begin")
            con.execute(
                "update scenario set budget_k = ?, benefit_confidence = ?, readiness_bar = ?",
                [budget_k, confidence / 100, bar],
            )
            decisions = _rows(
                con,
                "select * from mart_decisions order by "
                "case decision when 'Pause' then 0 when 'Fund' then 1 when 'Later' then 2 else 3 end, "
                "announced desc, npv_k desc",
            )
            flows = _rows(con, "select * from int_cash_flows order by initiative_id, year")
            controls = _rows(
                con,
                "select c.*, c.score < s.readiness_bar as below_bar from controls c cross join scenario s",
            )
            delivery = _rows(con, "select * from mart_delivery order by adoption_pct")
            con.execute("rollback")
        finally:
            con.close()
    for d in decisions:
        d["years"] = [f for f in flows if f["initiative_id"] == d["id"]]
        d["controls"] = [c for c in controls if c["initiative_id"] == d["id"]]
    funded = [d for d in decisions if d["decision"] == "Fund"]
    return {
        "scenario": {"budget_k": budget_k, "confidence": confidence, "bar": bar},
        "decisions": decisions,
        "roadmap": roadmap(decisions),
        "delivery": delivery,
        "totals": {
            "funded": len(funded),
            "spend_k": sum(d["first_year_ask_k"] for d in funded),
            "npv_k": sum(d["npv_k"] for d in funded),
            "paused": sum(d["decision"] == "Pause" for d in decisions),
        },
    }


def money(k: float) -> str:
    return f"-${-k / 1000:.2f}M" if k < 0 else f"${k / 1000:.2f}M"


def memo(result: dict) -> str:
    s, t, ds = result["scenario"], result["totals"], result["decisions"]
    lines = [
        "To: Executive steering committee",
        "Subject: Where the AI and data budget should go",
        "",
        (f"Fund {t['funded']} initiatives for {money(t['spend_k'])} of a {money(s['budget_k'])} first year budget. "
        f"Three year net present value: {money(t['npv_k'])}, counting {s['confidence']}% of claimed benefit."),
    ]
    for d in ds:
        if d["decision"] == "Pause" and d["announced"]:
            fixes = [c for c in d["controls"] if c["below_bar"]]
            lines += ["", f"Pause: {d['name']}. It has been announced, and it is not ready.",
                      (f"It is held by {d['failed_gates']}. The {money(d['npv_k'])} case stands if these are fixed "
                      f"first, at a cost of {money(d['fix_cost_k'])}:")]
            lines += [f"- {c['fix']}." for c in fixes]
            lines += ["Proposed message: the commitment holds, the launch date moves, and the data work starts now."]
    for d in ds:
        if d["decision"] == "Stop" and d["announced"]:
            lines += ["", (f"Withdraw: {d['name']}. It has been announced, but at this confidence it costs more "
                          f"than it returns ({money(d['npv_k'])} over three years).")]
    for label, head in (("Fund", "Fund now"), ("Pause", "Also paused"), ("Later", "Later"), ("Stop", "Stop")):
        group = [d for d in ds if d["decision"] == label and not (label in ("Pause", "Stop") and d["announced"])]
        if group:
            lines += ["", f"{head}:"] + [f"- {d['name']}: {d['reason']}." for d in group]
    troubled = [r for r in result["delivery"] if r["verdict"] != "On track"]
    if troubled:
        lines += ["", "Work already in delivery that needs a decision:"]
        lines += [f"- {r['name']}: {r['verdict'].lower()}. {r['next_step']}" for r in troubled]
    return "\n".join(lines)
