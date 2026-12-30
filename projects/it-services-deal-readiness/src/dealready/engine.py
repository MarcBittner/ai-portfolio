from .data import MULTIPLES, RISKS, WHEN


def assess(c: dict) -> dict:
    lines = c["lines"]
    revenue = sum(x["revenue"] for x in lines)
    if revenue <= 0:
        raise ValueError("lines: total revenue must be above zero")
    top = sorted(c["top_customers"], reverse=True)
    if sum(top) > revenue:
        raise ValueError("top_customers: together they exceed total revenue")
    gross = sum(x["revenue"] * x["gross_margin"] / 100 for x in lines)
    mix = [{**x, "share": x["revenue"] / revenue, "gross_profit": x["revenue"] * x["gross_margin"] / 100} for x in lines]
    recurring = sum(x["share"] for x in mix if x["kind"] == "recurring")
    top1 = top[0] / revenue if top else 0.0
    top5 = sum(top[:5]) / revenue

    accepted = sum(a["amount"] for a in c["add_backs"] if a["evidence"])
    rejected = sum(a["amount"] for a in c["add_backs"] if not a["evidence"])
    ebitda = c["reported_ebitda"] + accepted

    # Multiple follows where gross profit comes from, not revenue: resale dollars are thin.
    weight = gross if gross > 0 else 1
    base = sum(MULTIPLES[x["kind"]] * max(x["gross_profit"], 0) for x in mix) / weight
    adjustments = []
    if top1 > 0.15:
        adjustments.append({"why": f"Largest customer is {top1:.0%} of revenue", "turns": -1.0})
    elif top5 > 0.5:
        adjustments.append({"why": f"Top five customers are {top5:.0%} of revenue", "turns": -0.5})
    risks = []
    for key in c["risks"]:
        if key not in RISKS:
            raise ValueError(f"risks: unknown risk '{key}'")
        title, when, fix, turns = RISKS[key]
        risks.append({"title": title, "when": WHEN[when], "stage": when, "fix": fix, "turns": -turns})
        adjustments.append({"why": title, "turns": -turns})
    order = {"before": 0, "closing": 1, "diligence": 2}
    risks.sort(key=lambda r: (order[r["stage"]], r["turns"]))
    multiple = max(base + sum(a["turns"] for a in adjustments), 3.0)
    mid = max(ebitda, 0) * multiple

    questions = []
    if rejected:
        questions.append(f"Where is the proof for ${rejected:,.0f} of add-backs? Without it they are not counted.")
    if recurring < 0.5:
        questions.append(f"Only {recurring:.0%} of revenue recurs. How much of last year's project work repeated?")
    else:
        questions.append(f"{recurring:.0%} of revenue recurs. What is net revenue retention by customer cohort?")
    if top1 > 0.15:
        questions.append(f"One customer is {top1:.0%} of revenue. When does that contract end, and who owns it?")
    thin = [x["name"] for x in mix if x["gross_margin"] < 20]
    if thin:
        questions.append(f"Should {', '.join(thin).lower()} be shown net, as pass-through revenue?")

    return {
        "revenue": revenue, "gross_margin": gross / revenue, "recurring_share": recurring,
        "top1": top1, "top5": top5, "mix": mix,
        "reported_ebitda": c["reported_ebitda"], "accepted": accepted, "rejected": rejected,
        "adjusted_ebitda": ebitda, "margin": ebitda / revenue,
        "base_multiple": base, "adjustments": adjustments, "multiple": multiple,
        "value_low": mid * 0.9, "value_high": mid * 1.1,
        "risks": risks, "questions": questions,
        "verdict": "Fix first, then market" if any(r["stage"] == "before" for r in risks)
        else "Ready to market, with closing conditions" if risks else "Ready to market",
    }
