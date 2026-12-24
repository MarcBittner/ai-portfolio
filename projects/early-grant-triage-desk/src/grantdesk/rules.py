"""Every figure and every block is decided here; no model output reaches them."""

import re

from grantdesk.data import APPLICATIONS

TARGET_DAYS = 21
USUAL_MAX = 300_000
URGENT_DAYS = 14
WEIGHTS = {"theory": 0.4, "team": 0.3, "need": 0.3}
BY_ID = {a["id"]: a for a in APPLICATIONS}


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def due_in(app: dict) -> int:
    """Days until an answer is owed: the applicant's date or the reply target, whichever is first."""
    target = TARGET_DAYS - app["waited"]
    return target if app["needed_in"] is None else min(target, app["needed_in"])


def score(s: dict) -> float | None:
    """1 to 5 marks. Downside above 2 takes half a point per step."""
    if not all(s.get(k) for k in (*WEIGHTS, "downside")):
        return None
    base = sum(s[k] * w for k, w in WEIGHTS.items())
    return round(base - 0.5 * max(0, s["downside"] - 2), 2)


def needs_second(app: dict, s: dict) -> list[str]:
    why = []
    if app["amount"] > USUAL_MAX:
        why.append(f"${app['amount']:,} is above the usual ${USUAL_MAX:,} ceiling")
    if (s.get("downside") or 0) >= 4:
        why.append("downside risk is marked 4 or 5")
    return why


def check_decision(app: dict, s: dict, verdict: str, reason: str, second: str) -> str | None:
    if verdict not in ("fund", "decline"):
        return "the decision must be fund or decline"
    if len(reason.strip()) < 20:
        return "write a reason of at least 20 characters; it goes into the grant report"
    if verdict == "fund":
        if score(s) is None:
            return "mark all four criteria before funding"
        why = needs_second(app, s)
        if why and len(second.strip()) < 2:
            return f"a second grantmaker must be named: {' and '.join(why)}"
    return None


def queue(state: dict) -> list[dict]:
    rows = []
    for a in APPLICATIONS:
        s = state.get(a["id"], {})
        left = due_in(a)
        rows.append({k: a[k] for k in ("id", "title", "applicant", "track", "area", "amount", "waited",
                                        "private")}
                    | {"due_in": left, "urgent": left <= URGENT_DAYS and not s.get("verdict"),
                       "score": score(s), "verdict": s.get("verdict")})
    return sorted(rows, key=lambda r: (bool(r["verdict"]), r["due_in"], r["id"]))


def shortlist(state: dict, budget: int) -> dict:
    """Funded grants come out of the budget first; scored, undecided ones then fill it in score order."""
    funded = [r for r in queue(state) if r["verdict"] == "fund"]
    left = budget - sum(r["amount"] for r in funded)
    ranked = []
    for r in sorted((r for r in queue(state) if r["score"] is not None and not r["verdict"]),
                    key=lambda r: (-r["score"], r["amount"], r["id"])):
        fits = r["amount"] <= left
        if fits:
            left -= r["amount"]
        ranked.append(r | {"fits": fits})
    areas: dict[str, dict[str, int]] = {}
    for r in funded + [r for r in ranked if r["fits"]]:
        by_org = areas.setdefault(r["area"], {})
        by_org[r["applicant"]] = by_org.get(r["applicant"], 0) + r["amount"]
    spread = [{"area": area, "total": sum(orgs.values()), "orgs": len(orgs), "single": len(orgs) == 1}
              for area, orgs in sorted(areas.items())]
    return {"budget": budget, "funded": funded, "ranked": ranked, "left": left, "areas": spread,
            "unscored": sum(1 for r in queue(state) if r["score"] is None and not r["verdict"])}


def report(state: dict) -> dict:
    funded = [(BY_ID[i], s) for i, s in state.items() if s.get("verdict") == "fund"]
    public = [{"id": a["id"], "title": a["title"], "applicant": a["applicant"], "area": a["area"],
               "track": a["track"], "amount": a["amount"], "why": s["reason"]}
              for a, s in sorted(funded, key=lambda p: p[0]["id"]) if not a["private"]]
    hidden = [a for a, _ in funded if a["private"]]
    return {"grants": public, "public_total": sum(g["amount"] for g in public),
            "private_count": len(hidden), "private_total": sum(a["amount"] for a in hidden),
            "declined": sum(1 for s in state.values() if s.get("verdict") == "decline")}
