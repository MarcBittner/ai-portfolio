"""A review note, and a check that each figure and identifier in any note exists in the computed record."""

import re

from . import analysis, data, trace

TOKEN = re.compile(r"(?<![\w.])[A-Z]{1,4}-\d+(?:-F\d+)?|(?<![\w.-])[+-]?\d+(?:\.\d+)?(?![\w-]|\.\d)")


def write(run_id):
    run = data.RUNS[run_id]
    lines = [f"Run {run_id} on unit {run['unit']}: {len(analysis.findings(run_id))} finding(s)."]
    lines += [f"{f['id']} at {f['start_s']:g} s: {f['text']}" for f in analysis.findings(run_id)]
    return "\n".join(lines)


def sample_draft():
    """Stands in for a model's draft of R-102, with two planted errors."""
    found = analysis.findings("R-102")
    vib = next(f for f in found if f["channel"] == "vibration")
    return (f"Run R-102 on unit TA-002: subsynchronous vibration grew to {vib['value'] + 0.3:.2f} g "
            f"from {vib['start_s']:g} s. Bearing BR-31 should be pulled and inspected.")


def _allowed(run_id):
    unit = data.RUNS[run_id]["unit"]
    found = analysis.findings(run_id)
    ids = {run_id, unit, data.REFERENCE_RUN}
    text = write(run_id)
    for p in trace.unit(unit)["parts"]:
        ids.add(p["serial"])
        ids.update(x for x in (p["lot"], p["number"]) if x)
    numbers = {float(n) for n in TOKEN.findall(text) if not n[0].isalpha()}
    for f in found:
        ids.add(f["id"])
        numbers.update((f["start_s"], f["end_s"], f["value"], abs(f["value"])))
    return ids, numbers


def check(run_id, text):
    ids, numbers = _allowed(run_id)
    items = []
    for tok in TOKEN.findall(text):
        ok = tok in ids if tok[0].isalpha() else float(tok) in numbers
        items.append({"text": tok, "ok": ok})
    wrong = [i["text"] for i in items if not i["ok"]]
    return {"checked": len(items), "wrong": wrong, "passed": bool(items) and not wrong}
