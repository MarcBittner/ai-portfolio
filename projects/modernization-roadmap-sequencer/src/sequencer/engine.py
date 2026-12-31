"""Quarter-by-quarter placement under three limits: what must come first, people, and the yearly budget."""
from math import ceil

from .data import BY_ID, INITIATIVES

QUARTERS = 12


def label(q: int) -> str:
    return f"Y{q // 4 + 1} Q{q % 4 + 1}"


def _order(dropped: set[str]) -> list[dict]:
    needed: set[str] = set()

    def walk(i: str) -> None:
        if i not in needed:
            needed.add(i)
            for d in BY_ID[i]["needs"]:
                walk(d)

    for i in INITIATIVES:
        if i["cmmc"] and i["id"] not in dropped:
            walk(i["id"])
    rank = sorted(INITIATIVES, key=lambda i: (i["id"] not in needed, -i["value"] / i["cost"]))
    out: list[dict] = []
    seen: set[str] = set()

    def add(i: dict) -> None:
        if i["id"] in seen:
            return
        seen.add(i["id"])
        for d in i["needs"]:
            add(BY_ID[d])
        out.append(i)

    for i in rank:
        add(i)
    return [i for i in out if i["id"] not in dropped]


def plan(budget_k: int, team: int, hires_per_year: int, assessment_q: int, dropped: set[str]) -> dict:
    capacity = [float(team + hires_per_year * (q // 4)) for q in range(QUARTERS)]
    free = capacity[:]
    money = [float(budget_k)] * 3
    done: dict[str, int] = {}
    placed, deferred = [], []
    for item in _order(dropped):
        missing = [d for d in item["needs"] if d not in done]
        if missing:
            deferred.append({**item, "why": "Waits for: " + ", ".join(BY_ID[d]["name"].split(":")[0] for d in missing)})
            continue
        load = item["effort"] / item["quarters"]
        share = item["cost"] / item["quarters"]
        earliest = max((done[d] + 1 for d in item["needs"]), default=0)
        short = {"people": 0, "budget": 0}
        for start in range(earliest, QUARTERS - item["quarters"] + 1):
            span = range(start, start + item["quarters"])
            spend = [share * sum(1 for q in span if q // 4 == y) for y in range(3)]
            if any(free[q] + 1e-9 < load for q in span):
                short["people"] += 1
            elif any(spend[y] > money[y] + 1e-9 for y in range(3)):
                short["budget"] += 1
            else:
                for q in span:
                    free[q] -= load
                money = [money[y] - spend[y] for y in range(3)]
                done[item["id"]] = span[-1]
                placed.append({**item, "start": start, "end": span[-1], "waited": start - earliest,
                               "held_by": max(short, key=short.get) if start > earliest else ""})
                break
        else:
            if earliest > QUARTERS - item["quarters"]:
                why = "No time left in three years after what it depends on"
            else:
                why = "Not enough people" if short["people"] >= short["budget"] else "Over the yearly budget"
            deferred.append({**item, "why": why})

    required = [i for i in INITIATIVES if i["cmmc"]]
    late = [i for i in required if i["id"] not in done or done[i["id"]] >= assessment_q]
    total = sum(i["gaps"] for i in INITIATIVES)
    closed = sum(i["gaps"] for i in placed if i["end"] < assessment_q)
    busy = [round(capacity[q] - free[q], 2) for q in range(QUARTERS)]
    return {
        "placed": sorted(placed, key=lambda i: (i["start"], i["end"])),
        "deferred": deferred,
        "dropped": [BY_ID[i] for i in sorted(dropped)],
        "spend_by_year": [round(budget_k - m) for m in money],
        "capacity": capacity,
        "busy": busy,
        "gaps_total": total,
        "gaps_closed_by_assessment": closed,
        "late_for_assessment": [i["id"] for i in late],
        "ready": not late,
        "hires": [{"year": y + 1, "people": team + hires_per_year * y,
                   "peak_needed": ceil(max(busy[y * 4:y * 4 + 4]) - 1e-9)} for y in range(3)],
    }


def brief(p: dict, budget_k: int, assessment_q: int) -> str:
    short = lambda i: i["name"].split(":")[0]  # noqa: E731
    lines = [
        "Modernization brief (made-up sample data)",
        f"Budget ${budget_k}k a year. Assessment planned for {label(assessment_q)}.",
        ("Decision: the assessment date holds." if p["ready"] else
         "Decision needed: the assessment date does not hold. Late: " + ", ".join(short(BY_ID[i]) for i in p["late_for_assessment"]) + "."),
        f"Open gaps closed before the assessment: {p['gaps_closed_by_assessment']} of {p['gaps_total']}.",
    ]
    for y in range(3):
        names = [short(i) for i in p["placed"] if i["start"] // 4 == y]
        lines.append(f"Year {y + 1} (${p['spend_by_year'][y]}k): starts " + ("; ".join(names) if names else "nothing new") + ".")
    if p["deferred"]:
        lines.append("Not in the three years: " + "; ".join(f"{short(i)} ({i['why'].lower()})" for i in p["deferred"]) + ".")
    return "\n".join(lines)
