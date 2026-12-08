import math
import re

from rcn.library import (
    ENG_NET_WEEKS,
    HIRE_MIN_DENSITY,
    LABELLED,
    NEW_ASK,
    QUARTER_WEEKS,
    REQUESTS,
    SIZES,
    SLO_FREEZE_SHARE,
    TEAMS,
)


def _r(x: float) -> int:
    return int(x + 0.5)


def density(r: dict) -> float:
    return r["arr"] / r["weeks"]


def team_budget(key: str, scenarios: set[str]) -> dict:
    t = TEAMS[key]
    cap = t["capacity"] - (ENG_NET_WEEKS if key == "runtime" and "lose_runtime" in scenarios else 0)
    from rcn.library import BUGS
    bugs = sum(w for _, sev, w, _ in BUGS[key] if sev <= 2)
    oncall = _r(cap * t["oncall"])
    burn = 0.4 if key == "connectors" and "slo_fixed" in scenarios else t["burn"]
    net = cap - bugs - oncall
    freeze = _r(net * SLO_FREEZE_SHARE) if burn > 1 else 0
    borrowed = bugs if key == "connectors" and "borrow_bugs" in scenarios else 0
    return {"team": key, "name": t["name"], "slo": t["slo"], "capacity": cap, "bug_reserve": bugs, "oncall": oncall,
            "burn": burn, "slo_freeze": freeze, "borrowed": borrowed, "available": net - freeze + borrowed}


def _order(reqs: list[dict]) -> list[dict]:
    hard = sorted((r for r in reqs if r["deadline"]), key=lambda r: r["deadline"])
    rest = sorted((r for r in reqs if not r["deadline"]), key=lambda r: (-density(r), r["id"]))
    return hard + rest


def plan(scenarios: set[str] | frozenset[str] = frozenset(), extra: list[dict] | None = None) -> dict:
    scenarios = set(scenarios)
    reqs = [dict(r) for r in REQUESTS] + ([dict(NEW_ASK)] if "new_ask" in scenarios else []) + [dict(r) for r in extra or []]
    budgets = {k: team_budget(k, scenarios) for k in TEAMS}
    end: dict[str, float] = {}
    items: dict[str, dict] = {}
    for key, b in budgets.items():
        pace = b["available"] / QUARTER_WEEKS
        cursor = 0.0
        used = 0
        for r in _order([r for r in reqs if r["team"] == key]):
            row = r | {"density": round(density(r), 1), "start": None, "end": None, "status": "deferred", "why": "", "late_by": 0}
            items[r["id"]] = row
            if r["dep"] and r["dep"] not in end:
                row["why"] = f"waits on {r['dep']}, which is not committed"
                continue
            if pace <= 0:
                row["why"] = "no capacity left after reserves"
                continue
            start = max(cursor, end.get(r["dep"], 0.0))
            fin = start + r["weeks"] / pace
            if fin > QUARTER_WEEKS + 1e-6:
                row["why"] = f"needs {r['weeks']} weeks; {max(b['available'] - used, 0)} left"
                continue
            cursor, used = fin, used + r["weeks"]
            end[r["id"]] = fin
            row |= {"status": "committed", "start": round(start, 1), "end": round(fin, 1)}
            if r["deadline"] and fin > r["deadline"]:
                row["late_by"] = math.ceil(fin - r["deadline"])
        b["committed"] = used
        b["idle"] = b["available"] - used
    rows = list(items.values())
    deferred = [r for r in rows if r["status"] == "deferred"]
    late = [r for r in rows if r["late_by"]]
    unfunded_hard = [r for r in deferred if r["deadline"]]
    policy = []
    for b in budgets.values():
        if b["borrowed"]:
            policy.append(f"Borrowing {b['borrowed']} weeks of the sev1/sev2 bug reserve on {b['name']} breaks fix-bugs-first.")
    policy += [f"{r['id']} {r['title']} misses its deadline in week {r['deadline']} by {r['late_by']} week(s)." for r in late]
    policy += [f"{r['id']} {r['title']} has a hard deadline and is not committed." for r in unfunded_hard]
    return {"scenarios": sorted(scenarios), "budgets": list(budgets.values()), "items": rows,
            "committed_arr": sum(r["arr"] for r in rows if r["status"] == "committed"),
            "deferred_arr": sum(r["arr"] for r in deferred),
            "committed_weeks": sum(b["committed"] for b in budgets.values()),
            "idle_weeks": sum(b["idle"] for b in budgets.values()),
            "blocked": bool(policy), "policy": policy, "hiring": hiring(budgets, deferred)}


def hiring(budgets: dict, deferred: list[dict]) -> dict:
    out = []
    for key, b in budgets.items():
        gap = sum(r["weeks"] for r in deferred if r["team"] == key and density(r) >= HIRE_MIN_DENSITY)
        nxt = TEAMS[key]["next_pipeline"]
        if gap < ENG_NET_WEEKS:
            verdict, why = "no", "no high-value work is left unfunded"
        elif b["burn"] > 1:
            verdict, why = "no", "the SLO budget is spent; reliability work comes first and a new engineer would not fix it"
        elif nxt < ENG_NET_WEEKS:
            verdict, why = "no", f"the gap is {gap} weeks this quarter but only {nxt} weeks of high-value work is queued next quarter, a spike"
        else:
            verdict, why = "hire", f"{gap} weeks of high-value work unfunded now and {nxt} weeks queued next quarter"
        out.append({"team": key, "name": b["name"], "gap_weeks": gap, "next_quarter_weeks": nxt, "verdict": verdict, "why": why})
    best = max((h for h in out if h["verdict"] == "hire"), key=lambda h: h["gap_weeks"], default=None)
    for h in out:
        if h["verdict"] == "hire" and h is not best:
            h["verdict"], h["why"] = "no", "one hire per quarter; the larger gap goes first (" + h["why"] + ")"
    return {"teams": out, "hire": best["team"] if best else None, "hire_name": best["name"] if best else None}


def diff(base: dict, new: dict) -> dict:
    b = {r["id"]: r for r in base["items"]}
    out = {"bumped": [], "newly_committed": [], "late": []}
    for r in new["items"]:
        old = b.get(r["id"])
        if old and old["status"] == "committed" and r["status"] == "deferred":
            out["bumped"].append(r["id"])
        elif r["status"] == "committed" and (not old or old["status"] == "deferred"):
            out["newly_committed"].append(r["id"])
        if r["late_by"] and not (old and old["late_by"]):
            out["late"].append(r["id"])
    return out


KEYWORDS = {
    "connectors": ("connector", "capture", "source", "postgres", "mysql", "salesforce", "oracle", "cdc"),
    "runtime": ("checkpoint", "recovery", "backfill", "encrypt", "renam", "restart", "failover", "node loss"),
    "control": ("sign-on", "role", "invoice", "usage", "metering", "api", "terraform", "console", "dashboard", "billing", "tenant"),
    "transforms": ("sql", "derivation", "preview", "sample documents"),
    "ai": ("assistant", "model", "llm", "summarize", "plain-english", "suggest"),
}
LARGE = ("new source", "general availability", "survive", "guarantee", "invoice", "writes a transform")
SMALL = ("quick", "terraform", "test a", "summarize", "flags")


def baseline(text: str) -> dict:
    low = text.lower()
    scores = {k: sum(w in low for w in ws) for k, ws in KEYWORDS.items()}
    best = max(scores.values())
    team = max(scores, key=scores.get) if best else None
    size = "L" if any(w in low for w in LARGE) else "S" if any(w in low for w in SMALL) else "M"
    return {"team": team, "size": size}


HELD_OUT = [
    ("Rate-limit the Salesforce capture so it stops tripping API quotas", "connectors", "M"),
    ("Replay a window of events after a destination outage without duplicates", "runtime", "L"),
    ("Show which user changed a materialization in the audit log", "control", "M"),
    ("Autocomplete column names in the SQL derivation editor", "transforms", "S"),
    ("Use the model to propose a collection schema from three sample documents", "ai", "M"),
    ("Flag expired credentials before a capture fails", "connectors", "S"),
]
_ANSWER = re.compile(r"team\s*[=:]\s*(connectors|runtime|control|transforms|ai)\b.*?size\s*[=:]\s*([SML])\b", re.I | re.S)


def parse_answer(text: str) -> dict | None:
    m = _ANSWER.search(text)
    return {"team": m.group(1).lower(), "size": m.group(2).upper()} if m else None


def evalset() -> dict:
    def score(rows):
        n = len(rows)
        out = {"n": n, "team": sum(baseline(t)["team"] == tm for t, tm, _ in rows), "size": sum(baseline(t)["size"] == s for t, _, s in rows)}
        per = {}
        for k in TEAMS:
            sub = [r for r in rows if r[1] == k]
            per[k] = f"{sum(baseline(t)['team'] == k for t, _, _ in sub)}/{len(sub)}"
        return out | {"per_team": per}
    return {"tuned_on": score(LABELLED), "held_out": score(HELD_OUT)}


def intake_item(arr: int, source: str, team: str, size: str, rid: str = "N1") -> dict:
    return {"id": rid, "title": "Incoming request", "source": source, "team": team, "weeks": SIZES[size], "arr": arr, "deadline": None, "dep": None}


def selftest() -> list[dict]:
    base = plan()
    cases = [
        ("base: hard deadlines R1 and R2 committed on time", all(i["status"] == "committed" and not i["late_by"] for i in base["items"] if i["id"] in ("R1", "R2"))),
        ("base: connectors spend 15 weeks on the SLO freeze", next(b for b in base["budgets"] if b["team"] == "connectors")["slo_freeze"] == 15),
        ("base: Oracle capture committed, warehouse merge deferred", {i["id"]: i["status"] for i in base["items"]}["R3"] == "committed" and {i["id"]: i["status"] for i in base["items"]}["R4"] == "deferred"),
        ("base: plan is not blocked", not base["blocked"]),
        ("base: runtime is the one hire", base["hiring"]["hire"] == "runtime"),
        ("SLO fix: the warehouse merge is unlocked", "R4" in diff(base, plan({"slo_fixed"}))["newly_committed"]),
        ("lose runtime engineer: encryption misses its deadline", "R2" in diff(base, plan({"lose_runtime"}))["late"]),
        ("borrow bug reserve: blocked by policy", plan({"borrow_bugs"})["blocked"]),
        ("never exceed available weeks", all(b["committed"] <= b["available"] for s in ({"lose_runtime"}, {"new_ask"}, {"slo_fixed"}) for b in plan(s)["budgets"])),
        ("dependency respected: R12 never starts before R1 ends", all(
            next(i for i in p["items"] if i["id"] == "R12")["start"] is None
            or next(i for i in p["items"] if i["id"] == "R12")["start"] >= next(i for i in p["items"] if i["id"] == "R1")["end"]
            for p in (plan(), plan({"slo_fixed"})))),
    ]
    return [{"case": c, "ok": bool(ok)} for c, ok in cases]
