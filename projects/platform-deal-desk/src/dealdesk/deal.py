from datetime import date

from .data import DEALS, MECHANICS, PLATFORMS, STAGES, TODAY

QUIET_DAYS = 14


def get(deal_id):
    return next((d for d in DEALS if d["id"] == deal_id), None)


def policy(platform, mechanics):
    rules = PLATFORMS[platform]["rules"]
    out = []
    for m in mechanics:
        level, text = rules.get(m, ("clear", "No rule against it in this platform's sample policy."))
        out.append({"mechanic": m, "label": MECHANICS[m], "level": level, "text": text})
    return sorted(out, key=lambda r: ["blocked", "condition", "clear"].index(r["level"]))


def _case(t, ctr_pct):
    installs = t["impressions"] * ctr_pct / 100 * t["install_pct"] / 100
    added = installs * t["incremental_pct"] / 100
    retained = added * t["d30_pct"] / 100
    cost = t["fee"] + t["rewards_cost"] + t["media"]
    return {"installs": round(installs), "added": round(added), "retained": round(retained),
            "cost": round(cost), "cost_per_retained": round(cost / retained, 2) if retained else None,
            "max_fee": round(t["target_cost"] * retained - t["rewards_cost"] - t["media"])}


def value(t):
    """Base case, and the same terms with the click rate halved."""
    base, low = _case(t, t["ctr_pct"]), _case(t, t["ctr_pct"] / 2)
    if base["max_fee"] <= 0:
        verdict, why = "walk", "Even with no fee, items and media cost more than the players are worth."
    elif t["fee"] > base["max_fee"]:
        verdict, why = "counter", f"The fee is ${t['fee'] - base['max_fee']:,.0f} above the most this deal can carry."
    elif t["fee"] > low["max_fee"]:
        verdict, why = "guarantee", "Worth it only if the click rate holds: ask for a delivery guarantee."
    else:
        verdict, why = "sign", "Within target even at half the click rate."
    return {"base": base, "low": low, "verdict": verdict, "why": why}


def flags(d, today=TODAY):
    out = []
    blocked = [r for r in policy(d["platform"], d["mechanics"]) if r["level"] == "blocked"]
    if blocked:
        out.append(f"Planned activation breaks platform policy: {blocked[0]['label'].lower()}")
    if not d["next_step"]:
        out.append("No next step")
    elif d["due"] and date.fromisoformat(d["due"]) < today:
        out.append(f"Next step {(today - date.fromisoformat(d['due'])).days} days overdue")
    if STAGES.index(d["stage"]) > 0 and not d["decision_maker"]:
        out.append("No decision maker on their side")
    if d["last_contact"] and (today - date.fromisoformat(d["last_contact"])).days > QUIET_DAYS:
        out.append(f"Quiet for {(today - date.fromisoformat(d['last_contact'])).days} days")
    return out


def board():
    rows = []
    for d in DEALS:
        rows.append({**d, "platform_name": PLATFORMS[d["platform"]]["name"],
                     "platform_kind": PLATFORMS[d["platform"]]["kind"],
                     "flags": flags(d), "verdict": value(d["terms"])["verdict"]})
    return sorted(rows, key=lambda r: (-len(r["flags"]), r["due"] or "9999"))


def review(d, delivered):
    t = d["terms"]
    short = max(0, t["impressions"] - delivered["impressions"])
    make_good = round(t["fee"] * short / t["impressions"]) if t["impressions"] else 0
    actual = {**t, **delivered, "fee": t["fee"] - make_good}
    planned, got = _case(t, t["ctr_pct"]), _case(actual, actual["ctr_pct"])
    cost = got["cost_per_retained"]
    if cost is not None and cost <= t["target_cost"]:
        call = "Renew on the same terms."
    elif cost is not None and cost <= t["target_cost"] * 1.5:
        call = "Renew only at a lower fee with a delivery guarantee."
    else:
        call = "Do not renew in this form."
    return {"shortfall_impressions": short, "make_good": make_good, "planned": planned,
            "actual": got, "target_cost": t["target_cost"], "call": call}


def brief(d, terms, mechanics):
    checks = policy(d["platform"], mechanics)
    blocked = [r for r in checks if r["level"] == "blocked"]
    if blocked:
        raise ValueError("Remove what the platform blocks first: " + "; ".join(r["label"] for r in blocked))
    v = value(terms)
    b = v["base"]
    lines = [f"{d['title']} with {PLATFORMS[d['platform']]['name']}",
             f"Stage: {d['stage']}. Owner: {d['owner']}. Next: {d['next_step'] or 'not set'}"
             + (f" by {d['due']}" if d["due"] else ""),
             f"We get: {d['we_get']}.", f"We give: {d['we_give']}.",
             f"Expected: {b['added']:,} added installs, {b['retained']:,} still playing after 30 days, "
             + (f"${b['cost_per_retained']:,.2f} each" if b["retained"] else "no retained players")
             + f" (target ${terms['target_cost']:,.0f}).",
             f"Call: {v['why']}", "Marketing: campaign dates, creative and the media booking.",
             "Community: announcement, moderation cover and player questions."]
    product = ["items and drop inventory"] if terms["rewards_cost"] else []
    if "account_link" in mechanics:
        product.append("account linking and unlinking")
    lines.append(f"Product: {', '.join(product) or 'nothing to build'}.")
    lines += [f"Condition: {r['text']}" for r in checks if r["level"] == "condition"]
    return "\n".join(lines)
