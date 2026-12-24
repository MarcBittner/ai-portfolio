"""The words for a plan: what to ask, why, what a no costs, and the record of the decision."""

from datetime import date

from .models import Answer, Setup

WAYS = {"pause": "pausing the project", "late_answer": "answering later but before launch", "light": "a light review",
        "vendor": "using vendor days", "move_launch": "moving the launch", "extend_fix": "a later fix date"}


def day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%a} {d.day} {d:%b}"


def number(x: float) -> str:
    return f"{x:g}"


def count(x: float, word: str) -> str:
    return f"{number(x)} {word}{'' if x == 1 else 's'}"


def names(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def what(g: dict) -> str:
    title = g["title"]
    match g["give"]:
        case "pause":
            return f"Pause “{title}” for this plan ({count(g['days'], 'day')} freed)"
        case "late_answer":
            return f"Answer the review of “{title}” by {day(g['new_date'])}, not {day(g['old_date'])}. The launch holds"
        case "light":
            return f"Give “{title}” a light review of {count(g['days'], 'day')}"
        case "vendor":
            return f"Send “{title}” to the vendor: {count(g['days'], 'day')}, ${g['money']:,}"
        case "move_launch":
            return f"Move the launch of “{title}” from {day(g['old_date'])} to {day(g['new_date'])}"
    return f"Sign a later fix date for “{title}”: {day(g['new_date'])}, not {day(g['old_date'])}"


def if_no(no: dict | None) -> tuple[list[str], str]:
    """The steps that take over after a no, and what they cost."""
    if no is None:
        return [], "The plan is redone."
    steps = [what(g) if g["give"] not in ("breach", "none")
             else f"“{g['title']}” {'lands even later' if g['item'] in no['later'] else 'misses its date'}"
             for g in no["adds"]]
    steps += [f"“{title}” makes its date after all" for title in no["saved"]]
    if no["misses"] > 0:
        return steps, f"{count(no['misses'], 'more missed date')}"
    if no["worse"]:
        return steps, "as many missed dates, but worse ones" if no["misses"] == 0 else "fewer missed dates, but worse ones"
    if no["cost_change"] > 0:
        return steps, f"{count(no['cost_change'], 'more point')} given up"
    return steps, "costs nothing more"


def pinch_text(plan: dict) -> str:
    p = plan["pinch"]
    if not p and plan["nobody"]:
        return f"Nobody on the team has the skills for {count(len(plan['nobody']), 'piece')} of work."
    if not p:
        return "The days add up, but not with one owner for each piece of work."
    only = "one person" if len(p["people"]) == 1 else f"{len(p['people'])} people"
    return (f"Only {only} can do {count(len(p['items']), 'piece')} of work due by {day(p['by'])}: {names(p['people'])}. "
            f"The work needs {number(p['needed'])} days and they have {number(p['available'])}.")


def after_promise(g: dict) -> str | None:
    if not g["late"] or g["give"] == "late_answer":
        return None
    return f"The answer comes {day(g['late']['answer'])}. It was promised by {day(g['late']['promise'])}."


def ask_note(g: dict, plan: dict) -> str:
    steps, price = if_no(g["if_no"])
    return "\n".join([
        f"Decision needed this week: {what(g)}.", *filter(None, [after_promise(g)]), "",
        f"Why: {pinch_text(plan)}",
        f"What is at stake: this work touches {g['risk']}." if g["risk"] != "no sensitive data"
        else "What is at stake: no sensitive data, so this is about time and not about exposure.",
        f"If the answer is no ({price}):" if steps else "If the answer is no, the plan is redone.",
        *[f"- {step}" for step in steps],
        "", "This is a recommendation from Security. The decision is yours.",
    ])


def late_what(e: dict) -> str:
    return f"The fix for “{e['title']}” lands {day(e['lands'])}, {count(e['days_late'], 'day')} after its date"


def late_why(e: dict) -> str:
    rule = ("A later date may be signed as an exception." if e["can_extend"]
            else "This one may not be extended, so it goes up as overdue.")
    return (f"It was due {day(e['due'])}. Security hands over by {day(e['handover'])}, then Engineering needs "
            f"{count(e['eng_days'], 'working day')}. {rule}")


def late_note(e: dict) -> str:
    return "\n".join([
        f"Overdue P{e['level']}: {late_what(e)}.", "", f"What is at stake: {e['data']}.", late_why(e),
        "Ask: start the fix on the day of the hand-over.",
        "Tell me today if the exposed path can be switched off until then.",
    ])


def breach_what(b: dict) -> str:
    if b["reason"] == "nobody":
        return f"Nobody on the team can do “{b['title']}”"
    if b["reason"] == "no_room":
        return f"“{b['title']}” does not fit in these weeks at all"
    if b["lands"]:
        return f"The fix for “{b['title']}” lands {day(b['lands'])}, due {day(b['date'])}"
    return f"“{b['title']}” is only done on {day(b['finish'])}, too late for {day(b['date'])}"


def breach_note(b: dict) -> str:
    closed = [f"- {WAYS[r['give']]}: {r['why']}" for r in b["ruled_out"]]
    return "\n".join([f"Needs a decision above both of us: {breach_what(b)}.", "", f"What is at stake: {b['data']}.",
                      "Ways out that are closed:", *closed])


def add_words(plan: dict) -> dict:
    plan["pinch_text"] = None if plan["fits"] else pinch_text(plan)
    for g in plan["gives"]:
        steps, price = if_no(g["if_no"])
        g |= {"what": what(g), "after_promise": after_promise(g), "if_no_steps": steps, "if_no_price": price, "note": ask_note(g, plan)}
    for e in plan["already_late"]:
        e |= {"what": late_what(e), "why": late_why(e), "note": late_note(e)}
    for b in plan["breaches"]:
        b |= {"what": breach_what(b), "note": breach_note(b)}
        for r in b["ruled_out"]:
            r["way"] = WAYS[r["give"]]
    return plan


def record(setup: Setup, answers: list[Answer], plan: dict) -> str:
    titles = {i.id: i.title for i in setup.items}
    lines = [f"# Security team plan from {day(setup.start.isoformat())} {setup.start.year}, {setup.weeks} weeks", "",
             "## Why something has to give", "", plan["pinch_text"] or "Everything fits. Nothing gives way.", ""]

    def section(title: str, rows: list[str]) -> None:
        lines.extend([f"## {title}", "", *(rows or ["- None"]), ""])

    section("Agreed", [f"- {g['what']}. Agreed by {g['to']}." for g in plan["gives"] if g["agreed"]])
    section("Still to be agreed", [f"- {g['what']}. Ask {g['to']}." for g in plan["gives"] if not g["agreed"]])
    section("Refused", [f"- {titles[a.item]}: {WAYS[a.give]}" for a in answers
                        if a.answer == "refused" and a.item in titles])
    section("Escalated", [f"- {e['what']}. To {e['to']}." for e in [*plan["breaches"], *plan["already_late"]]])
    section("Red lines that applied", [f"- {titles[i['item']]}: {WAYS[r['give']]} is not allowed. {r['why']}."
                                       for i in plan["items"] if not i["later"] for r in i["red_lines"]])
    section("Finding priorities", [f"- {titles[i['item']]}: P{i['level']}, fix by {day(i['fix_due'])}. "
                                   f"{'; '.join(i['why'])}." for i in plan["items"] if i["level"]])
    return "\n".join(lines)
