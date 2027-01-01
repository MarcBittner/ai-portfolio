"""The process document that goes with the automation, written from the map and the replay."""
from .model import PERSON, Map, Settings
from .replay import RECENT_DAYS, pct, shown_order

MODES = {"alone": "sends alone", "approve": "a person approves", "person": "a person answers"}


def _cell(text: str) -> str:
    return " ".join(text.replace("|", "/").split())


def markdown(m: Map, result: dict, s: Settings) -> str:
    by = {p["id"]: p for p in result["paths"]}
    out = ["# Support automation: process sheet", "", "## Goal", "", m.goal.strip() or "Not written down yet.", "", "## Steps", ""]
    tops = [x for x in m.steps if x.exception_of is None]
    out += [f"{n}. When {x.say()}: **{x.answer}**" for n, x in enumerate(tops, 1)]
    out += [f"{len(tops) + 1}. Otherwise: **{PERSON}** ({result['no_step']} of {result['tickets']} closed tickets)", "",
            "## Exceptions", ""]
    out += [f"- Step {n}, except when {e.say()}: **{e.answer}**" for n, x in enumerate(tops, 1)
            for e in m.steps if e.exception_of == x.id] or ["None found yet."]
    out += ["", "## Who sends", "", "| When | Answer | Checked | Wrong | At worst | Limit | Decision | Why |",
            "|---|---|---|---|---|---|---|---|"]
    for x in shown_order(m):
        p = by[x.id]
        when = ("except when " if x.exception_of else "") + x.say()
        counted = x.answer != PERSON and p["checked"]
        out.append("| " + " | ".join(map(_cell, [
            when, x.answer, str(p["checked"]), str(p["wrong"]), pct(p["worst"]) if counted else "-",
            "always a person" if p["risk"] == "restricted" else pct(p["limit"]) if x.answer != PERSON else "-",
            MODES[p["mode"]], p["reason"]])) + " |")
    out += ["", ("Checked means: closed tickets kept back from the search for exceptions, two of every five. "
            "Wrong means: the agent's last answer was another one."), "", "## Data rules", "",
            "- Names, email addresses, phone numbers, researcher IDs and links are masked before a model reads a ticket.",
            "- Tickets that mention patients, participants, passports, health or bank details go to a person, not to a model.",
            "- Restricted answers stay with a person.", "", "## Stop rule", "",
            ("- At the end of each day every step that sends alone is judged again. At odds of 20 to 1 that it is four times "
            "worse than its limit, it stops and a person approves."),
            f"- A step that was too often wrong in the last {RECENT_DAYS} days is not released, however good it was before.",
            "", "## Limits set by the support lead", "",
            f"- Information: at most {s.information_limit:g}% wrong. Account change: at most {s.account_limit:g}% wrong.",
            f"- Reading a draft takes {s.review_minutes:g} minutes, putting a wrong reply right {s.rework_minutes:g} minutes."]
    return "\n".join(out) + "\n"
