"""Every initiative, team, price and figure here is made up."""

QUARTERS = ("Q1", "Q2", "Q3")
TEAMS = {"inhouse": "In-house engineers", "partner": "Outsourced developers", "qa": "Outsourced QA"}
CAPACITY = {"inhouse": 48, "partner": 40, "qa": 24}
PARTNER_WEEK_COST = 3200
EVIDENCE = {"measured": (1.0, "measured on our own traffic"), "estimate": (0.7, "our team's estimate"), "claim": (0.25, "vendor claim, not yet tried")}
CONTROLS_FIRST = ("checkout", "billing")


def _item(key, name, why, inhouse, partner, qa, sales, losses, evidence, needs=()):
    return {"id": key, "name": name, "why": why, "work": {"inhouse": inhouse, "partner": partner, "qa": qa},
            "sales": sales, "losses": losses, "evidence": evidence, "needs": list(needs)}


INITIATIVES = [
    _item("gates", "Release gates and one-click rollback", "Releases break sign-up about twice a month.", 18, 10, 14, 0, 11000, "measured"),
    _item("billing", "Replace the homegrown renewal job", "Old code only two people understand; failed renewals lose members.", 40, 20, 14, 0, 16000, "estimate"),
    _item("checkout", "Rebuild the checkout on phones", "Most visitors are on phones and many leave at payment.", 26, 34, 16, 27000, 0, "estimate"),
    _item("site", "Patch and harden the WordPress marketing site", "Plugins are months behind; a break-in would take the front door down.", 6, 16, 6, 0, 7000, "estimate"),
    _item("data", "One clean member and plan record", "Three systems disagree about who is a member.", 34, 18, 8, 4000, 3000, "estimate"),
    _item("search", "Faster provider search", "Search takes four seconds; a test on part of the traffic showed more sign-ups when faster.", 10, 20, 8, 9000, 0, "measured"),
    _item("aitests", "AI-drafted regression tests, reviewed by QA", "A two-week trial cut test writing time by about a third.", 6, 0, 10, 0, 4000, "measured", ("gates",)),
    _item("aichat", "AI answers for member support", "A vendor says it will close 40% of tickets.", 14, 22, 8, 0, 18000, "claim", ("data",)),
]
BY_ID = {i["id"]: i for i in INITIATIVES}
DEFAULT_ORDER = ["checkout", "aichat", "search", "billing", "data", "gates", "site", "aitests"]


def plan(order: list[str], reserve: int = 20, extra_partner: int = 0) -> dict:
    """order: funded initiative ids, first served first. reserve: % of in-house time kept for incidents. extra_partner: bought weeks per quarter."""
    free = [{"inhouse": CAPACITY["inhouse"] * (100 - reserve) / 100, "partner": CAPACITY["partner"] + extra_partner, "qa": CAPACITY["qa"]} for _ in QUARTERS]
    total = [dict(f) for f in free]
    finished: dict[str, int] = {}
    rows = []
    for key in order:
        item = BY_ID[key]
        left = dict(item["work"])
        unfunded = [n for n in item["needs"] if n not in order]
        later = [n for n in item["needs"] if n in order and order.index(n) > order.index(key)]
        unfinished = [n for n in item["needs"] if n in order and n not in later and finished.get(n) is None]
        used = []
        if not (unfunded or later or unfinished):
            start = max((finished[n] + 1 for n in item["needs"]), default=0)
            for q in range(start, len(QUARTERS)):
                took = 0
                for team in TEAMS:
                    n = min(left[team], free[q][team])
                    free[q][team] -= n
                    left[team] -= n
                    took += n
                if took > 0.01:
                    used.append(q)
                if sum(left.values()) < 0.01:
                    finished[key] = q
                    break
        done = finished.get(key)
        note = ""
        if unfunded:
            note = "Cannot start: needs " + ", ".join(BY_ID[n]["name"] for n in unfunded) + ", which is not funded."
        elif later:
            note = "Cannot start: move " + ", ".join(BY_ID[n]["name"] for n in later) + " above it."
        elif unfinished:
            note = "Cannot start: what it needs does not finish inside these three quarters."
        elif done is None:
            note = f"Slips: {round(sum(left.values()))} person-weeks are left after Q3."
        rows.append({"id": key, "name": item["name"], "quarters": [QUARTERS[q] for q in used], "done": None if done is None else QUARTERS[done], "note": note})

    worth, waiting = 0.0, []
    for item in INITIATIVES:
        monthly = (item["sales"] + item["losses"]) * EVIDENCE[item["evidence"]][0]
        done = finished.get(item["id"])
        months = 0 if done is None else 12 - 3 * (done + 1)
        worth += monthly * months
        if done is None:
            waiting.append({"name": item["name"], "per_month": round(monthly), "funded": item["id"] in order})
    waiting.sort(key=lambda w: -w["per_month"])

    risks = []
    gates = finished.get("gates")
    for key in CONTROLS_FIRST:
        done = finished.get(key)
        if done is not None and (gates is None or gates >= done):
            risks.append(f"{BY_ID[key]['name']} goes live before release gates and rollback are in place.")
    if reserve < 15:
        risks.append(f"Only {reserve}% of in-house time is kept for incidents; the last year needed about 20%.")
    if "aichat" in order:
        risks.append("AI support is counted at a quarter of the vendor's figure until a trial on our own tickets says more.")
    risks += [f"{r['name']}: {r['note']}" for r in rows if r["note"]]

    load = [{"quarter": QUARTERS[q], "teams": [{"team": TEAMS[t], "used": round(total[q][t] - free[q][t]), "capacity": round(total[q][t])} for t in TEAMS]} for q in range(len(QUARTERS))]
    cost = extra_partner * len(QUARTERS) * PARTNER_WEEK_COST
    result = {"rows": rows, "load": load, "risks": risks, "waiting": waiting, "worth": round(worth), "extra_cost": cost}
    if extra_partner and [x["done"] for x in plan(order, reserve)["rows"]] == [x["done"] for x in rows]:
        risks.append(f"The extra outsourced weeks cost {_money(cost)} and nothing goes live sooner: they are not the limit here.")
    result["note"] = _note(result)
    return result


def _money(n: float) -> str:
    return f"${n:,.0f}"


def _note(r: dict) -> str:
    done = [x for x in r["rows"] if x["done"]]
    lines = ["Technology plan, next three quarters (made-up figures)", ""]
    lines.append("We deliver:" if done else "We deliver: nothing yet.")
    lines += [f"- {x['name']}, live end of {x['done']}" for x in done]
    if r["waiting"]:
        lines += ["", "We are not delivering, and what waiting costs each month:"]
        lines += [f"- {w['name']}: {_money(w['per_month'])}" + (" (funded, does not finish)" if w["funded"] else "") for w in r["waiting"]]
    if r["risks"]:
        lines += ["", "Risks to accept or fix:"] + [f"- {x}" for x in r["risks"]]
    lines += ["", f"Worth in the first 12 months, weighted by how sure we are: {_money(r['worth'])}. Extra partner spend: {_money(r['extra_cost'])}."]
    return "\n".join(lines)


def catalogue() -> dict:
    items = [{**i, "evidence_text": EVIDENCE[i["evidence"]][1], "counted": EVIDENCE[i["evidence"]][0]} for i in INITIATIVES]
    return {"initiatives": items, "order": DEFAULT_ORDER, "teams": TEAMS, "capacity": CAPACITY, "week_cost": PARTNER_WEEK_COST}
