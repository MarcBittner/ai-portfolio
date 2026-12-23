from .data import LETTERS, SES

MAX_POC_WEEKS = 6

QUESTIONS = {
    "metrics": "What number would have to move for this project to count as a success, and where is it today?",
    "buyer": "Who signs for a purchase of this size, and what do they need to see before they do?",
    "criteria": "Which three requirements will decide this, and how will each one be measured?",
    "process": "What are the steps and dates between a successful test and a signed order?",
    "paper": "Who reviews security, legal and purchasing terms, and how long did the last one take?",
    "pain": "What did the last failure cost you, and what happens if nothing changes this year?",
    "champion": "Who inside will argue for change when we are not in the room?",
    "competition": "What has your current supplier offered to keep this workload where it is?",
}


def score(deal) -> int:
    return sum(e["score"] for e in deal["evidence"].values())


def verdict(deal) -> tuple[str, str]:
    s = {k: e["score"] for k, e in deal["evidence"].items()}
    total = score(deal)
    if total <= 6 and (s["buyer"] == 0 or s["pain"] == 0):
        return "Walk away", "Thin evidence and no buyer or no pain. Move the engineer to a winnable account."
    missing = [LETTERS[k] for k in ("pain", "champion", "buyer", "metrics") if s[k] == 0]
    if total >= 11 and not missing:
        return "Pursue", "Buyer, pain, champion and metrics are on record."
    why = f"No evidence yet for: {', '.join(missing)}." if missing else f"Score {total} of 16 is below 11."
    return "Close the gaps", why


def poc_blockers(deal) -> list[str]:
    out = []
    ev = deal["evidence"]
    if ev["buyer"]["score"] == 0:
        out.append("No economic buyer named.")
    if ev["champion"]["score"] == 0:
        out.append("No champion inside the account.")
    crit = deal["criteria"]
    if len(crit) < 2:
        out.append(f"Needs at least 2 success criteria; has {len(crit)}.")
    for c in crit:
        if not c["target"].strip():
            out.append(f"'{c['test']}' has no measurable target.")
        elif not c["agreed"]:
            out.append(f"'{c['test']}' is not agreed by the buyer.")
    if not deal["poc_weeks"]:
        out.append("No end date.")
    elif deal["poc_weeks"] > MAX_POC_WEEKS:
        out.append(f"{deal['poc_weeks']} weeks is longer than the {MAX_POC_WEEKS} week limit.")
    return out


def summary(deals) -> dict:
    commit = sum(d["value"] for d in deals if d["rep_call"] == "Commit")
    backed = sum(d["value"] for d in deals if d["rep_call"] == "Commit" and verdict(d)[0] == "Pursue")
    return {"commit": commit, "backed": backed,
            "walk": sum(verdict(d)[0] == "Walk away" for d in deals),
            "poc_ready": sum(not poc_blockers(d) for d in deals), "deals": len(deals)}


def coaching(deals) -> list[dict]:
    out = []
    for se in SES:
        mine = [d for d in deals if d["se"] == se]
        avg = {k: sum(d["evidence"][k]["score"] for d in mine) / len(mine) for k in LETTERS}
        weak = sorted(avg, key=lambda k: avg[k])[:3]
        out.append({"se": se, "accounts": [d["account"] for d in mine],
                    "weak": [{"key": k, "name": LETTERS[k], "question": QUESTIONS[k]} for k in weak]})
    return out


def tco(tb, old_support, old_kw, old_hours, new_price, new_support, new_kw, new_hours, years=5) -> dict:
    """Five year cost. Money per usable TB; power at $0.14 per kWh and admin time at $95 an hour."""
    def run(kw, hours):
        return (kw * 24 * 365 * 0.14 + hours * 12 * 95) * years
    old = tb * old_support * years + run(old_kw, old_hours)
    new = tb * (new_price + new_support * years) + run(new_kw, new_hours)
    saved_per_year = tb * (old_support - new_support) + (run(old_kw, old_hours) - run(new_kw, new_hours)) / years
    months = round(tb * new_price / saved_per_year * 12) if saved_per_year > 0 else None
    return {"incumbent": round(old), "proposed": round(new), "saving": round(old - new), "payback_months": months}
