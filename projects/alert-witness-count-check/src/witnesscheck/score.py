"""All runs, counted into four things that are never averaged, and what the group costs more."""

from functools import lru_cache

from . import faults
from .lines import load_alerts, load_truth

OUTCOMES = ("right", "wrong", "rightly to a person", "needlessly to a person")
KINDS = {"none": "nothing broken", "false": "one false line", "silent": "an agent silent",
         "wrong": "an agent sure and wrong"}
COST = ("tokens_in", "tokens_out", "usd", "seconds")


def kind(fault: str) -> str:
    return KINDS[fault.split("-")[0]]


def _empty() -> dict:
    return {k: dict.fromkeys((*OUTCOMES, "runs"), 0) for k in (*KINDS.values(), "with a fault")}


def _count(table: dict, fault: str, result: str) -> None:
    for key in [kind(fault)] + (["with a fault"] if fault != "none" else []):
        table[key][result] += 1
        table[key]["runs"] += 1


@lru_cache(maxsize=1)
def everything() -> dict:
    alerts, truth, answers = load_alerts(), load_truth(), faults.load_answers()
    out = {"cells": [], "group": _empty(), "alone": _empty(), "cost": {}}
    for who, alone, menu in (("group", False, faults.GROUP_FAULTS), ("alone", True, faults.SINGLE_FAULTS)):
        cost = {"calls": 0, "lines_read": 0, "waited": 0.0, **dict.fromkeys(COST, 0)}
        for alert_id, alert in alerts.items():
            for fault in menu:
                run = faults.play(alert, truth[alert_id]["verdict"], fault, answers, alone=alone)
                verdict = run["result"].verdict
                result = faults.outcome(verdict, truth[alert_id]["verdict"])
                _count(out[who], fault, result)
                if not alone:
                    out["cells"].append({"alert": alert_id, "fault": fault, "verdict": verdict, "outcome": result})
                if fault == "none":  # cost is taken from the runs where every call was a recorded one
                    cost["calls"] += len(run["calls"])
                    cost["lines_read"] += sum(c["lines_read"] for c in run["calls"])
                    cost["waited"] += next(e["at"] for e in run["events"] if e["event"] == "verdict")
                    for used in run["usage"]:
                        for key in COST:
                            cost[key] += used[key]
        out["cost"][who] = {k: round(v, 2) for k, v in cost.items()}
    out["not_better"] = [
        k for k in (KINDS["none"], KINDS["false"], KINDS["silent"], KINDS["wrong"])
        if _share(out["group"][k], "wrong") >= _share(out["alone"][k], "wrong")
    ]
    return out


def _share(row: dict, key: str) -> float:
    return row[key] / row["runs"]
