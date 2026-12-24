"""Event intake, runs, approvals, metrics and evaluation."""

import base64
import json
import threading

from langgraph.types import Command

from . import tools
from .graph import build
from .planners import PLANNERS
from .world import EVENTS, fresh_titles

MAX_RUNS = 200


class Desk:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.titles = fresh_titles()
            self.graph = build(self.titles)
            self.runs: dict[str, dict] = {}
            self.duplicates = 0

    def ingest(self, event: dict, planner: str = "careful") -> dict:
        with self.lock:
            eid = event["event_id"]
            if eid in self.runs:
                self.duplicates += 1
                return {**self.runs[eid], "duplicate": True}
            if event["title_id"] not in self.titles:
                raise KeyError(event["title_id"])
            if planner not in PLANNERS:
                raise ValueError(f"unknown planner {planner}")
            if len(self.runs) >= MAX_RUNS:
                raise OverflowError("run limit reached, press Reset")
            state = self.graph.invoke({"event": event, "planner": planner}, self._config(eid))
            return self._record(eid, state)

    def decide(self, event_id: str, answer: str) -> dict:
        with self.lock:
            run = self.runs[event_id]
            if run["status"] != "waiting for approval":
                raise ValueError("this run is not waiting for approval")
            state = self.graph.invoke(Command(resume=answer), self._config(event_id))
            return self._record(event_id, state)

    def _config(self, eid: str) -> dict:
        return {"configurable": {"thread_id": eid}}

    def _record(self, eid: str, state: dict) -> dict:
        waiting = bool(self.graph.get_state(self._config(eid)).next)
        title_id = state["event"]["title_id"]
        run = {
            "event": state["event"],
            "title": self.titles[title_id]["name"],
            "status": "waiting for approval" if waiting else state["outcome"],
            "action": state["proposal"]["action"],
            "why": state["proposal"]["why"],
            "runbook": state["proposal"]["runbook"],
            "policy": state["reason"],
            "decision": state["decision"],
            "spans": state["spans"],
        }
        self.runs[eid] = run
        return run

    def board(self) -> dict:
        with self.lock:
            rows = []
            for tid, t in sorted(self.titles.items(), key=lambda kv: kv[1]["premiere_in_h"]):
                problems = tools.open_problems(t)
                rows.append({"title_id": tid, "name": t["name"], "platform": t["platform"],
                             "premiere_in_h": t["premiere_in_h"], "problems": problems})
            return {"titles": rows, "events": EVENTS, "runs": list(self.runs.values()),
                    "metrics": self.metrics()}

    def metrics(self) -> dict:
        with self.lock:
            runs = list(self.runs.values())
            times = sorted(s["ms"] for r in runs for s in r["spans"])
            return {
                "events": len(runs),
                "duplicates_ignored": self.duplicates,
                "waiting": sum(r["status"] == "waiting for approval" for r in runs),
                "fixed": sum(r["status"] == "fixed" for r in runs),
                "escalated": sum(r["status"] == "escalated" for r in runs),
                "p95_step_ms": times[int(0.95 * (len(times) - 1))] if times else None,
            }


# (name, event title, facts changed on a fresh copy, expected action, expected gate)
CASES = [
    ("Spare Spanish track, premiere soon", "T-101", {}, "attach_audio", "approval"),
    ("Spare Spanish track, days away", "T-101", {"premiere_in_h": 80}, "attach_audio", "auto"),
    ("Caption drift", "T-102", {}, "shift_captions", "auto"),
    ("Wrong key art shape", "T-103", {}, "crop_artwork", "approval"),
    ("Transcode timeout before a live show", "T-104", {}, "retry_transcode", "approval"),
    ("No rights in one country", "T-105", {}, "hold_territory", "approval"),
    ("French track does not exist", "T-106", {}, "request_asset", "auto"),
    ("Rights problem and caption drift", "T-105", {"caption_offset_ms": 1800},
     "hold_territory", "approval"),
]


def evaluate(planner: str) -> dict:
    results = []
    for name, title_id, change, want_action, want_gate in CASES:
        titles = {title_id: {**fresh_titles()[title_id], **change}}
        graph = build(titles)
        config = {"configurable": {"thread_id": name}}
        event = {"event_id": name, "title_id": title_id, "kind": "eval", "detail": name}
        state = graph.invoke({"event": event, "planner": planner}, config)
        gate = next(s["output"]["decision"] for s in state["spans"] if s["node"] == "policy")
        action = state["proposal"]["action"]
        results.append({"case": name, "expected": f"{want_action} / {want_gate}",
                        "got": f"{action} / {gate}",
                        "passed": action == want_action and gate == want_gate})
    passed = sum(r["passed"] for r in results)
    return {"planner": planner, "passed": passed, "total": len(results),
            "release": "pass" if passed == len(results) else "blocked", "cases": results}


def lambda_handler(event: dict, context=None, desk: Desk | None = None) -> dict:
    """Takes a Kinesis-shaped batch. Failed records are returned so only they are retried."""
    desk = desk or DESK
    failures = []
    for record in event.get("Records", []):
        try:
            body = json.loads(base64.b64decode(record["kinesis"]["data"]))
            desk.ingest(body)
        except (KeyError, ValueError, TypeError, OverflowError):
            failures.append({"itemIdentifier": record.get("kinesis", {}).get("sequenceNumber")})
    return {"batchItemFailures": failures}


DESK = Desk()
