"""Log coverage gaps, computed from the logs and the rules: what we cannot see, and which detection that blinds."""

from gwdetect import data, engine, logs

GAP_MIN = 45
FILL_MIN = 0.9


def _type_filter(r: dict) -> list:
    return [c for c in engine.version(r)["where"] if c[0] == "type"]


def report() -> dict:
    d = data.day()
    evs = d["events"]
    sources = []
    for name, s in logs.SOURCES.items():
        mine = [e for e in evs if e["src"] == name]
        hb = sorted(e["t"] for e in mine if e["type"] == "log_heartbeat")
        gaps = [{"from": logs.clock(a), "to": logs.clock(b), "minutes": b - a} for a, b in zip(hb, hb[1:], strict=False) if b - a > GAP_MIN]
        sources.append({"name": name, "what": s["what"], "collected": s["collected"], "events": len([e for e in mine if e["type"] != "log_heartbeat"]),
                        "lag_minutes": logs.LAG[name], "blind_windows": gaps, "rules": [r["id"] for r in engine.rules() if name in r["src"]]})
    fields = []
    for r in engine.rules():
        rel = [e for e in evs if e["src"] in r["src"] and all(engine._cond(e, c) for c in _type_filter(r))]
        if not rel:
            continue
        for f in r["needs"]:
            fill = sum(1 for e in rel if f in e) / len(rel)
            if fill < FILL_MIN:
                fields.append({"rule": r["id"], "field": f, "fill": round(fill, 2), "events": len(rel),
                               "effect": "rule cannot use this field" if fill == 0 else "rule sees it on only part of the events"})
    uncollected = [{"source": n, "what": s["what"], "rules": [], "events_in_it_per_answer_key": len([e for e in d["uncollected"] if e["src"] == n])}
                   for n, s in logs.SOURCES.items() if not s["collected"]]
    todo = []
    for u in uncollected:
        todo.append(f"Collect {u['source']} ({u['what']}): no detection can exist for it until it is ingested.")
    for s in sources:
        for w in s["blind_windows"]:
            todo.append(f"{s['name']}: no heartbeat {w['from']} to {w['to']} ({w['minutes']} min). Treat that window as unobserved and alarm on heartbeat silence.")
    for f in fields:
        todo.append(f"{f['rule']}: field '{f['field']}' present on {int(f['fill'] * 100)}% of events. Ask the source owner for it or document the limit in the runbook.")
    return {"sources": sources, "field_gaps": fields, "uncollected": uncollected, "todo": todo}
