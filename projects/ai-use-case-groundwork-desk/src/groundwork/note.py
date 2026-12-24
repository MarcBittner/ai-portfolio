"""The note to leadership. Plain code: every line comes from the plan on the screen."""
from .model import TO_USE, Workbook


def money(n: int) -> str:
    return f"${n:,}"


def note(wb: Workbook, p: dict) -> str:
    asked = {r.id: r for r in wb.requests}
    rows = p["requests"]
    promised = sorted((r for r in rows if r["verdict"] == "promise"), key=lambda r: r["finish"])
    s = wb.settings
    worth = f"They are worth about {money(p['value'])} by the end of the year."
    out = [f"AI plan for the next {s.horizon} weeks", "", f"We can promise {len(promised)} of {len(rows)} requests. {worth}"]

    def section(title: str, lines: list[str]) -> None:
        if lines:
            out.extend(["", title, *(f"- {line}" for line in lines)])

    margin = f"if work runs {s.overrun_percent}% over"
    section(f"Commit to (still on time {margin})",
            [f"{asked[r['id']].name}: week {r['finish']}" for r in promised if r["firm"]])
    section(f"Aim for, and say so (late {margin})",
            [f"{asked[r['id']].name}: week {r['finish']}, needed by week {r['deadline']}" for r in promised if not r["firm"]])
    section("Not in this plan", [f"{asked[r['id']].name}. {r['why']}" for r in rows if r["verdict"] != "promise"])
    section("Stop", [f"{g['name']} ({g['role']}, {g['weeks']} weeks left). No promise needs it."
                     for g in p["in_progress"] if not g["needed"] and not g["keep"]])
    section("Signatures to ask for now", [f"{j['name']}, {j['end'] - j['start']} weeks" for j in p["schedule"]
                                          if j["kind"] == "wait"])
    hire = max((x for x in p["levers"] if x["key"].startswith("role:")), key=lambda x: x["net"], default=None)
    if hire:
        verdict = "pays for itself this year" if hire["net"] > 0 else "does not pay for itself this year"
        section("Next hire", [f"{hire['name']} {verdict}: {money(hire['gain'])} gained for {money(hire['spend'])} spent."])
    section("Agreement readings we overrode",
            [f"{a.name}, to {TO_USE[u]}: {x.reason.strip()}" for a in wb.agreements for u, x in a.answers.items()
             if x.reason.strip()])
    return "\n".join(out)
