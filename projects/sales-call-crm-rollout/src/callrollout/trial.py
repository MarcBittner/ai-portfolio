"""Runs one call through the chosen set-up, as the finished automation would."""
from datetime import date

from . import check, gateway, rules


def run(text: str, day: date, routes: dict[str, str], modes: dict[str, str]) -> dict:
    ruled = rules.read(text, day)
    out, notes, names, trouble = {}, {}, {}, ""

    def settle(field: str, value: str, quote: str, by: str) -> None:
        value = check.clean(field, value)
        if not value:
            return
        why = check.problem(field, value, quote, text, day)
        if why:
            notes[field] = f"{by.capitalize()} said {value!r}. Stopped: {why}."
        else:
            out[field] = {"value": value, "quote": quote, "by": by, "action": modes.get(field, "confirm")}

    for f, route in routes.items():
        if "rules" in route.split("+"):
            settle(f, *ruled[f], "rules")
    asked = {}
    for size in ("small", "large"):
        want = [f for f, route in routes.items() if size in route.split("+") and f not in out]
        if not want or trouble:
            continue
        try:
            got, names[size] = gateway.ask(size, want, text, day)
        except gateway.GatewayError as e:
            trouble = str(e)
            continue
        asked[size] = want
        for f, (value, quote) in got.items():
            settle(f, value, quote, size)

    for f, route in routes.items():
        if f in out:
            out[f]["action"] = "auto" if out[f]["action"] == "auto" else "confirm"
            out[f]["note"] = notes.get(f, "")
            continue
        parts = route.split("+")
        lost = (trouble and ("small" in parts or "large" in parts)) or "run" in parts
        if lost and "rules" not in parts and ruled[f][0]:
            out[f] = {"value": ruled[f][0], "quote": ruled[f][1], "by": "rules", "action": "confirm",
                      "note": "The plan's reader did not answer, so a rule did. A stand-in never writes itself."}
        else:
            hint = "The rep types this one." if route == "hand" else "Nothing usable was found, so the rep is asked."
            out[f] = {"value": "", "quote": "", "by": "", "action": "ask", "note": notes.get(f) or hint}
    if asked:
        who = " and ".join(f"{size} ({names[size]})" for size in asked)
        note = f"A model read this call just now: {who}." + (f" Then: {trouble} Rules filled in." if trouble else "")
    elif trouble:
        note = f"{trouble} You are reading plain rules, no model."
    elif any("run" in route.split("+") for route in routes.values()):
        note = "The added run is a list of answers, so it cannot read a new call. You are reading plain rules, no model."
    else:
        note = "This set-up needed no model for this call. You are reading plain rules."
    return {"by": "model" if asked else "rules", "note": note, "asked": asked, "fields": {f: out[f] for f in routes}}
