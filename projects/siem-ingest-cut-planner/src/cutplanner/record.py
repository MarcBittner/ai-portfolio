"""The decision, the money and the two files a team would commit: a change record and a filter config."""

import math

import yaml

from . import replay


def money(ws, result, tier):
    tiers = ws.contract["tiers"]
    today = tiers[ws.contract["current_tier"]]
    proposed = tiers[tier] + result["archive_usd_per_year"]
    return {"today_usd": today, "tier_usd": tiers[tier], "archive_usd": result["archive_usd_per_year"],
            "total_usd": round(proposed, 2), "saving_usd": round(today - proposed, 2)}


def smallest_tier(ws, gb, growth_pct):
    """The cheapest commit that still holds this volume after a year of growth."""
    return next((t for t in ws.contract["tiers"] if gb * (1 + growth_pct / 100) <= t), None)


def whole(n):
    """Half goes up, as in the browser: the signed record and the page must show one number."""
    return f"{math.floor(n + 0.5):,}"


HEADLINES = {
    "blocked": "Do not apply: it breaks a retention rule",
    "short": "Not enough: this cut does not fit the tier",
    "signoff": "Needs a named risk owner: detection is given up",
    "clear": "Clear to apply: no working detection is lost",
}


def _count(n, what):
    return f"{n} {what}" if n == 1 else f"{n} {what}s"


def verdict(result, target):
    reaches = result["gb_per_day"] <= target + 0.05
    reasons = []
    if result["retention_breaks"]:
        reasons.append(f"{_count(len(result['retention_breaks']), 'filter')} would delete records that must be kept")
    if result["lost"]:
        reasons.append(f"{_count(len(result['lost']), 'detection')} would stop working")
    if result["not_cleared"]:
        reasons.append(f"{_count(len(result['not_cleared']), 'detection')} on a filtered log source without a test case")
    if not reaches:
        reasons.append(f"still {whole(result['gb_per_day'] - target)} GB/day over the target")
    if result["retention_breaks"]:
        state = "blocked"
    elif not reaches:
        state = "short"
    elif result["lost"] or result["not_cleared"]:
        state = "signoff"
    else:
        state = "clear"
    headline = HEADLINES[state]
    if state == "clear" and not result["selected"]:
        headline = "No cut needed: today's volume already fits this tier"
    return {"state": state, "headline": headline, "reasons": reasons, "reaches_target": reaches}


def build(ws, result, tier, growth_pct):
    target = tier / (1 + growth_pct / 100)
    v, cash = verdict(result, target), money(ws, result, tier)
    cuts = {c["id"]: c for c in ws.cuts}
    rows = result["rules"]
    held = [r for r in rows if r["status"] == "holds"]
    lines = [
        "# SIEM ingest change record", "",
        f"**{v['headline']}**", "",
        f"- Commit tier to sign: {tier:,} GB/day (renewal in {ws.contract['renews_in_days']:.0f} days)",
        (f"- Indexed volume: {whole(result['gb_before'])} today, {whole(result['gb_per_day'])} after. "
         f"Target with {growth_pct:g}% growth: {whole(target)} GB/day"),
        (f"- Per year: ${whole(cash['total_usd'])} (tier ${whole(cash['tier_usd'])} plus archive "
         f"${whole(cash['archive_usd'])}), against ${whole(cash['today_usd'])} today"),
        f"- Detections proven on their test events: {len(held)} of {len(rows)}", "",
        "## Filters in this change", "",
    ]
    lines += [f"- `{i}`: {cuts[i]['title']} ({cuts[i]['source']}, {cuts[i]['action']})"
              for i in result["selected"]] or ["- none"]
    for title, names in (("Detection given up", result["lost"]),
                         ("Not proven (write a test first)", result["not_cleared"]),
                         ("Already broken before this change",
                          [r["title"] for r in rows if r["status"] == "failing"])):
        lines += ["", f"## {title}", ""]
        lines += [f"- {r['title']} ({r['level']}; {', '.join(r['techniques']) or 'no technique tag'}): "
                  f"{r['note']}" for r in rows if r["title"] in names] or ["- none"]
    if result["retention_breaks"]:
        lines += ["", "## Retention rule broken", ""]
        lines += [f"- {cuts[i]['title']}" for i in result["retention_breaks"]]
    lines += ["", "## What this does not prove", "",
              "- A rule is proven only for the attack cases written in its tests.",
              "- Volumes are projected from the sample events, not measured on the live pipeline.",
              "- Archived events can be searched later but raise no alert.", "",
              "Accepted by: ______________________   Date: __________", ""]
    return "\n".join(lines)


def config(ws, result, target):
    """The chosen filters in a vendor-neutral form, in the order the replay applied them."""
    chosen = [c for c in ws.cuts if c["id"] in result["selected"]]
    steps = []
    for action in ("drop", "archive", "sample", "trim"):
        for c in chosen:
            if c["action"] != action:
                continue
            step = {"id": c["id"], "source": c["source"], "action": action}
            if c["where"] is not None:
                step["where"] = c["where"]
            if c["keep_one_in"]:
                step["keep_one_in"] = c["keep_one_in"]
            if c["fields"]:
                step["remove_fields"] = c["fields"]
            steps.append(step)
    must = [r["title"] for r in result["rules"] if r["status"] == "holds"]
    head = f"# {verdict(result, target)['headline']}\n"
    return head + yaml.safe_dump({"filters": steps, "detections_that_must_still_fire": must},
                          sort_keys=False, width=100)


def card(ws, cut):
    """What one cut would do if it were the only one."""
    alone = replay.evaluate(ws, [cut["id"]])
    return {"id": cut["id"], "title": cut["title"], "source": cut["source"], "action": cut["action"],
            "saves_gb": round(alone["gb_before"] - alone["gb_per_day"], 1), "blinds": alone["lost"],
            "not_cleared": alone["not_cleared"], "retention": bool(alone["retention_breaks"])}
