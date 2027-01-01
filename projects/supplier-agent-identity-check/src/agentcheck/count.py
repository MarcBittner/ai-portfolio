"""Runs the 96 meetings whose right answers were written down before the checker existed."""

import json
import os
import pathlib

from .run import run
from .spec import Spec
from .world import make_world

MEETINGS = pathlib.Path(__file__).resolve().parents[2] / "data" / "meetings.json"


def run_all(world=None, pause=lambda: None):
    """`pause` is called before each meeting; raising from it ends the run."""
    world = world or make_world()
    meetings = json.loads(pathlib.Path(os.environ.get("MEETINGS_FILE", MEETINGS)).read_text())
    report = {"meetings": len(meetings), "honest": 0, "broken": 0, "broken_let_through": 0, "honest_stopped": 0,
              "ordinary": {"broken_let_through": 0, "honest_stopped": 0}, "wrong": [],
              "let_through_why": {}, "stopped_why": {}}
    for meeting in meetings:
        pause()
        outcome = run(world, Spec(**meeting["spec"]), compare_ordinary=True)
        expected = meeting["expect"]
        if (outcome.verdict, outcome.stopped_at) != (expected["verdict"], expected["check"]):
            report["wrong"].append(meeting["id"])
        honest = meeting["truth"] == "honest"
        report["honest" if honest else "broken"] += 1
        for name, hit in (("let_through_why", not honest and outcome.orders_received > 0),
                          ("stopped_why", honest and outcome.orders_received == 0)):
            if hit:
                report[name][meeting["why"]] = report[name].get(meeting["why"], 0) + 1
        for target, orders in ((report, outcome.orders_received), (report["ordinary"], outcome.ordinary_orders_received)):
            if honest and orders == 0:
                target["honest_stopped"] += 1
            if not honest and orders > 0:
                target["broken_let_through"] += 1
    return report
