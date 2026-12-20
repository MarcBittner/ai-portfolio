"""Weekly lead brief: facts and actions from code; a model may reword, never change numbers."""

import re

from lead_desk import pipeline


def facts(tasks: list[dict]) -> dict:
    m = pipeline.metrics(tasks)
    st = pipeline.stuck(tasks)
    ld = pipeline.load(tasks)
    top = pipeline.ranked(tasks)[0]
    actions = []
    for n, v in sorted(ld.items(), key=lambda kv: -kv[1]["pct"]):
        if v["pct"] > 100:
            actions.append(f"{n} is at {v['pct']}% of capacity: move work or reviews off {n}")
    for s in st:
        actions.append(f"{s['id']} has sat {s['days']} days in {s['stage']} (limit {s['sla']}), owner {s['owner']}")
    for b in pipeline.bouncing(tasks):
        actions.append(f"{b} bounced from QA twice: root-cause it before a third attempt")
    return {
        "headline": f"{m['open']} items open reaching {m['reach_open']:,} people; {m['released']} released this period.",
        "risk": f"{m['stuck']} item(s) past their stage limit; peak load {m['max_load_pct']}% of capacity.",
        "action": actions[0] if actions else "No intervention needed.",
        "best_next": f"Best reach per engineer-day: {top['id']} at {top['per_day']:,} people per day.",
        "all_actions": actions,
    }


def numbers(text: str) -> set[str]:
    return {n.rstrip(",") for n in re.findall(r"\d[\d,]*", text)}


def validate(rules: dict, reworded: dict) -> tuple[bool, str]:
    for k in ("headline", "risk", "action"):
        v = reworded.get(k)
        if not isinstance(v, str) or not v.strip():
            return False, f"model reply missing {k}"
        if numbers(v) != numbers(rules[k]):
            return False, f"model changed the numbers in {k}"
        if len(v) > 400:
            return False, f"{k} too long"
    return True, "ok"
