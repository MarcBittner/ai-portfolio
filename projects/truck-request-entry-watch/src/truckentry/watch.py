"""Six weeks of new requests, run one by one, with the random check and the weekly view of each broker."""

from .agent import Agent
from .data import BROKERS
from .forms import FIELDS
from .rules import Rule, differs, draw, judge

LOOK_BACK = 10
SAME_DAY_ALARM = 6
LIKENESS_ALARM = 0.85


def _figures(window: list) -> dict:
    last = window[-LOOK_BACK:]
    alike = [likeness for _, likeness in last if likeness is not None]
    return {"same_day": sum(same for same, _ in last), "of": len(last),
            "likeness": round(sum(alike) / len(alike), 3) if alike else None}


def _alarm(figures: dict) -> bool:
    if figures["of"] < LOOK_BACK:
        return False
    return figures["same_day"] >= SAME_DAY_ALARM or (figures["likeness"] or 1) < LIKENESS_ALARM


def _seen(item: dict, reading: dict) -> tuple[bool, float | None]:
    return reading["values"]["start_date"] == item["received"], reading["likeness"]


def six_weeks(world: dict, readings: dict, rule: Rule, agent: Agent) -> dict:
    windows = {b: [_seen(i, readings[i["id"]]) for i in world["past"] if i["broker"] == b] for b in BROKERS}
    usual = {b: _figures(windows[b]) for b in BROKERS}
    brokers = {b: {"alone": 0, "person": 0, "stopped": False, "after_stop": 0} for b in BROKERS}
    since_change = {b: [] for b in BROKERS}
    wrong_since = {b: 0 for b in BROKERS}
    nth = {b: 0 for b in BROKERS}
    system = {"late": 0, "resends": 0, "corrections": 0}
    noticed, checked, slips_found = None, 0, 0

    def enter(item, fields):
        outcome = agent.enter(item["ref"], fields)
        system["late"] += outcome == "saved, answer came too late"
        system["resends"] += item["kind"] == "resend" and outcome == "already there"
        system["corrections"] += item["kind"] == "correction" and outcome != "already there"

    for item in world["stream"]:
        broker, reading = item["broker"], readings[item["id"]]
        state = brokers[broker]
        windows[broker].append(_seen(item, reading))
        changed = reading["likeness"] is not None and reading["likeness"] < 1
        nth[broker] += changed

        if state["stopped"] or judge(item, reading, rule, world):
            state["person"] += 1
            enter(item, {f: item["right"][f] for f in FIELDS})
        else:
            state["alone"] += 1
            state["after_stop"] += noticed is not None
            fields = reading["values"]
            enter(item, fields)
            wrong = differs(fields, item["right"])
            if nth[broker]:
                wrong_since[broker] += bool(wrong)
                since_change[broker].append({"id": item["id"], "ref": item["ref"], "entered": fields["start_date"],
                                             "received": item["received"]})
            if draw(item["id"]) < rule.check_per_100:
                checked += 1
                misread = differs(fields, item["says"])
                slips_found += bool(wrong) and not misread
                if misread:
                    state["stopped"] = True
                    noticed = noticed or {"broker": broker, "id": item["id"], "how": "random check"}

        if not state["stopped"] and _alarm(_figures(windows[broker])):
            state["stopped"] = True
            noticed = noticed or {"broker": broker, "id": item["id"], "how": "broker figures"}
        if noticed and "nth" not in noticed and noticed["broker"] == broker:
            noticed |= {"nth": nth[broker], "received": item["received"], "wrong_before": wrong_since[broker],
                        "figures": _figures(windows[broker]), "usual": usual[broker]}

    system |= agent.totals()
    return {"requests": len(world["stream"]), "noticed": noticed, "brokers": brokers, "checked": checked,
            "slips_found": slips_found, "to_correct": since_change[noticed["broker"]] if noticed else [],
            "system": system}
