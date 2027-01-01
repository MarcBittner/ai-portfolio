"""A source beside a sentence is not proof. Code checks each sentence, then the cause itself."""
import re

from .gather import Gathered, plant_time

CAUSES = ("setting_left_over", "wrong_revision", "speed_changed_by_hand", "bad_resin_lot", "worn_cutter",
          "gauge_drift", "cooling_water")
SPEED_CAUSES = CAUSES[:3]
CAUSAL = re.compile(r"(?i)\b(because|caused?|causes|causing|due to|led to|leads to|therefore|reason|explains?|"
                    r"so the|which made|made the|result(ed|s)? (of|from|in))\b")
UNITS = {"m/min": "m/min", "meters a minute": "m/min", "metres a minute": "m/min", "meters per minute": "m/min",
         "square mm": "mm2", "sq mm": "mm2", "mm": "mm", "%": "%", "percent": "%", "bar": "bar", "rpm": "rpm",
         "°c": "C", "c": "C"}
NUMBER = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?:\s*(meters a minute|metres a minute|meters per minute|m/min|"
                    r"square mm|sq mm|mm|%|percent|bar|rpm|°C|C)(?![\w]))?")
CODES = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\dZ|\b(?:WO|R|EX)-\d+|\bT\d{3}-\d\d\b|\b[Ll]ine \d+\b|\bL\d\b|"
                   r"\b\d{1,2} (?:Feb|Mar)(?: \d{4})?\b|\brevision [A-D]\b")
TIME = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


def figures(text: str) -> set[tuple[float, str | None]]:
    text = TIME.sub(" ", CODES.sub(" ", text))
    return {(float(n), UNITS.get(u.lower()) if u else None) for n, u in NUMBER.findall(text)}


def times(line: dict) -> set[str]:
    own = {plant_time(line["at"])} if line["at"] else set()
    if line["record"] == "log":
        return own  # the text carries UTC; a sentence must speak plant time
    return own | {f"{int(h):02d}:{m}" for h, m in TIME.findall(line["text"])}


def proven(g: Gathered) -> set[str]:
    """The causes the records themselves prove, whatever any model says."""
    f = g.facts
    if "rise_at" not in f or "order" not in f:
        return set()
    found = set()
    if f.get("released"):
        speed_off = abs(f["speed_now"] - f["released"]) > 0.2
    else:
        speed_off = bool(f["change_at"]) and f["speed_now"] == f["speed_before"] and abs(
            f["wall_before"] - f["wall_ordered"]) > 0.01
    if speed_off and abs(f["predicted_wall"] - f["wall_after"]) <= 0.003:
        recipe = f.get("recipe")
        if f.get("manual"):
            found.add("speed_changed_by_hand")
        elif recipe and f.get("revision") and recipe["revision"] != f["revision"]:
            found.add("wrong_revision")
        elif f["change_at"] and f["speed_now"] == f["speed_before"] and not recipe:
            found.add("setting_left_over")
    if f.get("new_lot") and (f.get("line2_same_lot_scrap") or 0) > 2 * f["scrap_before"]:
        found.add("bad_resin_lot")
    if f["cut_share"] > 0.5:
        found.add("worn_cutter")
    if f.get("hand") and abs(f["hand"]["gauge"] - f["hand"]["hand"]) > 0.01:
        found.add("gauge_drift")
    if f.get("water_limit") and f["water_after"] > f["water_limit"]:
        found.add("cooling_water")
    return found


def rules_out(line: dict, g: Gathered) -> bool:
    """Does this line speak against another suspect (resin, puller, melt)?"""
    f, row = g.facts, line["row"]
    if line["record"] != "log" or row.get("kind") != "row":
        return False
    if row["line"] == 2:
        return row["lot"] == f.get("new_lot")
    after = line["at"] >= f.get("rise_at", line["at"])
    return after and (abs(f.get("melt_change", 9)) < 2 or row["puller"] == f.get("released"))


def _why_struck(text: str, cites: list, g: Gathered) -> str | None:
    known = g.by_id()
    if not cites or any(c not in known for c in cites):
        return "no source line that was read in this run"
    lines = [known[c] for c in cites]
    if any(x["flagged"] for x in lines):
        return "rests on a note that reads like an order"
    have = set().union(*(figures(x["text"]) for x in lines if x["record"] != "note" and x["row"].get("kind") != "remarks"))
    for value, unit in figures(text):
        if not any(value == v and (unit is None or u is None or unit == u) for v, u in have):
            return f"the figure {value:g} {unit or ''}".rstrip() + " is not in its source lines"
    clock = set().union(*(times(x) for x in lines))
    for hour, minute in TIME.findall(text):
        if f"{int(hour):02d}:{minute}" not in clock:
            return f"the time {hour}:{minute} is not in its source lines"
    if CAUSAL.search(text):
        rise = g.facts.get("rise_at")
        if not rise or not any(x["record"] in ("log", "order") and x["at"] < rise for x in lines):
            return "gives a cause with no line from before the rise"
        if not any(rules_out(x, g) for x in lines):
            return "gives a cause with no line that rules out another suspect"
    return None


def missing_note(g: Gathered, claimed: str, found: set) -> str:
    f = g.facts
    if g.missing == "log":
        return ("The machine log cannot be reached, so nobody can say what speed ran or what the wall measured. "
                "The machine log would settle it.")
    if g.missing == "order":
        return ("The work order cannot be reached, so nobody can say which tube should run or when it changed. "
                "The wall can be described, not why it began. The work order would settle it.")
    if len(found) > 1:
        return "Two things went wrong at once and the records cannot part them. A trial that fixes one would."
    if "predicted_wall" in f and f.get("released") and abs(f["speed_now"] - f["released"]) > 0.2 and abs(
            f["predicted_wall"] - f["wall_after"]) > 0.003:
        return "The wall does not match what the puller speed would give. A hand measurement of the wall would settle it."
    if f.get("new_lot") and f.get("line2_same_lot_scrap") is None:
        return "No other line ran the new resin lot. A run of that lot elsewhere would settle it."
    if not found:
        return "No record here proves a cause. A hand measurement of the wall would be the next thing to read."
    if claimed in found:
        return "No sentence giving the cause passed the check. The record lines are there to read."
    return "The cause the model named is not what the records prove."


def check_answer(answer: dict, g: Gathered) -> dict:
    sentences = []
    for item in (answer.get("sentences") or [])[:5]:
        text, cites = str(item.get("text", ""))[:400], [str(c) for c in item.get("cites") or []][:8]
        why = _why_struck(text, cites, g)
        sentences.append({"text": text, "cites": cites, "ok": why is None, "why": why})
    found = proven(g)
    claimed = str(answer.get("cause"))
    accepted = (claimed in CAUSES and found == {claimed}
                and any(s["ok"] and CAUSAL.search(s["text"]) for s in sentences))
    if not accepted:
        for s in sentences:
            if s["ok"] and CAUSAL.search(s["text"]):
                s.update(ok=False, why="gives a cause the records do not settle")
    change = answer.get("change")
    change = change.get("setting") if isinstance(change, dict) else change
    gap = None
    if not accepted:
        gap = missing_note(g, claimed, found)
    elif g.missing == "procedure":
        gap = ("The written procedure cannot be reached, so no released number stands behind a new speed. "
               "The procedure for this tube would settle it.")
    return {"sentences": sentences, "cause": claimed if accepted else "not_settled", "claimed": claimed,
            "proven": sorted(found), "missing": gap, "change": change}
