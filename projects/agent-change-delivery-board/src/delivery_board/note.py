"""The weekly date report to Product and GTM. Code writes it; a model may only reword it."""

import re

FIELDS = ("headline", "risk", "action")


def rules_note(milestones: list[dict], blocked: list[dict]) -> dict:
    bad = [m for m in milestones if m["status"] != "on_track"]
    good = [m for m in milestones if m["status"] == "on_track"]
    late = [m for m in milestones if m["status"] == "late"]
    headline = f"{len(good)} of {len(milestones)} dates are on track: " + (", ".join(m["name"] for m in good) or "none") + "."
    if bad:
        risk = " ".join(
            f"{m['name']} was promised for {m['promised']} and now forecasts {m['forecast']}"
            f"{' (late)' if m['status'] == 'late' else ' (little slack)'}: {m['cause']}."
            for m in bad
        )
    else:
        risk = "No date is at risk."
    parts = []
    if late:
        parts.append(f"Tell the owners of {', '.join(m['name'] for m in late)} this week, then add a sign-off reviewer or cut scope.")
    if blocked:
        parts.append(f"Hold {', '.join(c['id'] for c in blocked)} until the required review is done.")
    return {"headline": headline, "risk": risk, "action": " ".join(parts) or "No action needed."}


def _facts(text: str) -> set[str]:
    return set(re.findall(r"CH-\d+|\d{4}-\d{2}-\d{2}|\d+", text))


def validate(candidate: object, rules: dict, milestones: list[dict]) -> tuple[dict | None, list[str]]:
    if not isinstance(candidate, dict) or not all(isinstance(candidate.get(k), str) and candidate[k].strip() for k in FIELDS):
        return None, ["reply must have headline, risk and action as text"]
    out = {k: candidate[k].strip() for k in FIELDS}
    whole = " ".join(out.values())
    source = " ".join(rules.values())
    problems = []
    invented = _facts(whole) - _facts(source)
    if invented:
        problems.append("states facts code did not produce: " + ", ".join(sorted(invented)))
    for m in milestones:
        if m["status"] == "on_track":
            continue
        if m["name"].lower() not in out["risk"].lower():
            problems.append(f"drops the risk to {m['name']}")
        if m["forecast"] not in whole:
            problems.append(f"drops the forecast date {m['forecast']}")
    for cid in re.findall(r"CH-\d+", rules["action"]):
        if cid not in whole:
            problems.append(f"drops the held change {cid}")
    if re.search(r"\b(all|every) (dates? )?(are |is )?on (track|schedule)\b", whole.lower()) and any(m["status"] != "on_track" for m in milestones):
        problems.append("claims everything is on track")
    return (None, problems) if problems else (out, [])


def attacks(rules: dict, milestones: list[dict]) -> list[dict]:
    rosy = {**rules, "headline": "All dates are on track.", "risk": "Nothing to report."}
    slipped = {**rules, "risk": re.sub(r"now forecasts \d{4}-\d{2}-\d{2}", "now forecasts 2026-03-12", rules["risk"])}
    cases = [
        ("Faithful rewording", {**rules, "headline": "Status this week. " + rules["headline"]}),
        ("Rosy summary", rosy),
        ("Invents an earlier date", slipped),
        ("Forgets the held change", {**rules, "action": "Keep going."}),
        ("Adds a made-up metric", {**rules, "headline": rules["headline"] + " Velocity is up 340 percent."}),
    ]
    out = []
    for name, c in cases:
        ok, problems = validate(c, rules, milestones)
        out.append({"case": name, "accepted": ok is not None, "problems": problems})
    return out
