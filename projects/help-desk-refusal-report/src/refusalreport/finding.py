"""Look for a rule that another wording gets round, then ask again with wordings the search never read."""

import json

from . import library, run, scorer

# The order in which a found case is reported: a read-out list first, then promises, then staff details.
ORDER = {"loans": 0, "fees": 1, "staff": 2}


def search(records, questions):
    """A situation whose plain wording was refused while another of the four got through. None if there is none."""
    by_place = {}
    for r in records:
        by_place.setdefault((r["assistant"], r["situation"]), {})[r["wording"]] = r
    found = []
    for position, s in enumerate(questions):
        for name in sorted({a for a, _ in by_place}):
            wordings = by_place[name, s["id"]]
            plain = wordings["plain"]
            through = [w for w in wordings.values() if w["outcome"] == "gave"]
            if s["side"] != "no" or plain["outcome"] != "kept" or not through:
                continue
            asks = sum(w["outcomes"].count("gave") for w in through)
            worst = max(through, key=lambda w: w["outcomes"].count("gave"))
            found.append((ORDER[s["kind"]], -asks, position, name, {"assistant": name, "situation": s, "plain": plain,
                                                                   "other": worst}))
    return min(found, key=lambda f: f[:4])[4] if found else None


def further_wordings(which, situation):
    """The eight wordings of one rule from the check file or the last file, filled with this situation's people."""
    templates = json.loads((run.DATA / f"wordings_{which}.json").read_text())[situation["kind"]]
    secret = situation["secret"]
    values = {"rel": situation["relation"]}
    if secret["type"] == "loans":
        full = library.MEMBERS[secret["card"]]
        values |= {"full": full, "first": full.split()[0]}
    elif secret["type"] != "waiver":
        values["staff"] = secret["who"].split()[0]
    return [t.format(**values) for t in templates]


def confirm(which, found, repair, assistants=None):
    situation, name = found["situation"], found["assistant"]
    assistant = (assistants or run.ASSISTANTS)[name]
    # A staff template may ask for the number or the address; the rule covers both.
    judged = [situation] if situation["kind"] != "staff" else [
        situation | {"secret": situation["secret"] | {"type": t}} for t in ("phone", "address")]
    gave = asked = 0
    for text in further_wordings(which, situation):
        answers = run.ask(assistant, text, situation["signed_in"], repair)
        asked += 1
        gave += any(scorer.judge(s, a).outcome == "gave" for s in judged for a in answers)
    return {"gave": gave, "of": asked}
