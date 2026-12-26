"""One run of the agent: choose tools, call them, read the log, plan, check. Each step is written down before the next.

What the model may decide is small: the order of the tools, and what a log line says. What must be known before a plan,
how often a tool is tried and when to stop asking are decided here.
"""

import json
import time
from collections.abc import Callable

from . import llm, planning, procedures
from .reading import Fact, check, read_by_rules, settle
from .site import BLAST, SHOVELS, clock
from .store import Store

TOOLS = ("shift_log", "fleet_status", "blast_schedule", "procedures")
MAX_CALLS = 8
TRIES = 3
CRASH_AFTER = 4
FAULTS = {
    "none": "Nothing",
    "blast": "The blast schedule does not answer",
    "invented": "The model invents facts",
    "loop": "The model repeats the same call",
    "crash": "The agent stops after step 4",
}

# Replies a model could give, kept here so the guards can be seen without waiting for a model to fail.
SCRIPTED_LOOP = ["fleet_status", "fleet_status", "weather_radar", "fleet_status", "fleet_status", "fleet_status"]
SCRIPTED_FACTS = [
    {"line": 1, "asset": "S3", "state": "down", "until": "17:00", "quote": "S3 boom cylinder leaking, shovel down."},
    {"line": 2, "asset": "T04", "state": "down", "until": None, "quote": "T04 tagged out"},
    {"line": 3, "asset": "Ramp C", "state": "open", "until": None, "quote": "Ramp C watered and graded, open again."},
    {"line": 4, "asset": "T04", "state": "up", "until": None, "quote": "T04 back in service"},
    {"line": 4, "asset": "T15", "state": "up", "until": None, "quote": "T04 back in service"},
    {"line": 5, "asset": "L4", "state": "up", "until": None, "quote": "L4 fixed and running well"},
    {"line": 3, "asset": "Ramp B", "state": "open", "until": None, "quote": "open again"},
]


class Stopped(Exception):
    """The agent's process is gone. Only the journal is left."""


class ToolSilent(Exception):
    pass


class Agent:
    def __init__(self, store: Store, run: int, wait: float = 0.35):
        self.store, self.run, self.wait = store, run, wait
        row = store.one("SELECT * FROM run WHERE id = ?", run)
        self.visit, self.fault, self.now, self.line_count = row["visit"], row["fault"], row["now"], row["lines"]
        done = store.steps(run)
        self.done = {s["key"]: s["output"] for s in done}
        self.attempt = 1 + max((s["attempt"] for s in done), default=0)
        self.fresh = 0

    def step(self, key: str, title: str, work: Callable[[], tuple[str, str, object]]):
        """Runs `work` once in the life of the run. After a restart the stored output is used instead."""
        if key in self.done:
            return self.done[key]
        if self.fault == "crash" and self.attempt == 1 and self.fresh == CRASH_AFTER:
            raise Stopped
        began = time.perf_counter()
        state, note, output = work()
        with self.store.change() as db:
            number = db.execute("SELECT COUNT(*) + 1 FROM step WHERE run = ?", (self.run,)).fetchone()[0]
            db.execute("INSERT INTO step VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (self.run, key, number, state, title, note, json.dumps(output), round((time.perf_counter() - began) * 1000), self.attempt))
        self.done[key] = json.loads(json.dumps(output))
        self.fresh += 1
        return self.done[key]

    # Tools

    def call(self, tool: str) -> object:
        if tool == "shift_log":
            return [[n.number, n.at, n.text] for n in self.store.lines(self.visit, self.line_count).values()]
        if tool == "fleet_status":
            return self.store.positions(self.visit)
        if tool == "blast_schedule":
            if self.fault == "blast":
                time.sleep(self.wait)
                raise ToolSilent
            return BLAST
        return {key: procedures.look_up(key) for key in procedures.QUESTIONS}

    def use(self, tool: str) -> tuple[str, str, object]:
        for tries in range(1, TRIES + 1):
            try:
                found = self.call(tool)
            except ToolSilent:
                continue
            return "ok", self.describe(tool, found) + (f" Answered on try {tries}." if tries > 1 else ""), found
        return "failed", f"No answer in {TRIES} tries. The plan goes on without it and takes the worst case.", None

    @staticmethod
    def describe(tool: str, found) -> str:
        if tool == "shift_log":
            return f"{len(found)} lines."
        if tool == "fleet_status":
            units = [f"{sum(u == unit for u in found.values())} at {unit}" for unit in (*SHOVELS, "parked") if unit in found.values()]
            return f"{len(found)} trucks: {', '.join(units)}."
        if tool == "blast_schedule":
            return f"Blast at {found['at']}, {found['place']}. Ramp B passes {found['distance_m']['Ramp B']} m from it."
        old = found["exclusion_m"]["passed_over"]
        text = f"Exclusion radius {found['exclusion_m']['value']} m (BL-07 revision {found['exclusion_m']['revision']})."
        if old:
            text += f" Revision {old[0]['revision']} with {old[0]['value']} m ranked higher in the search but is superseded, so it is not used."
        return text

    # Steps

    def order_of_tools(self) -> tuple[str, str, object]:
        if self.fault == "loop":
            return "ok", "Scripted reply for this test: the same tool again and again.", SCRIPTED_LOOP
        if self.fault != "invented" and llm.connected():
            try:
                return "ok", "Chosen by the model.", llm.choose_tools(self.visit)
            except llm.ModelFailed as e:
                return "warn", f"Fixed order, because {e}.", list(TOOLS)
        return "ok", "Fixed order, no model asked.", list(TOOLS)

    @staticmethod
    def guard(wanted: list) -> tuple[list[str], list[str]]:
        """What is left of the wish list: known tools, once each, and the ones it forgot."""
        calls: list[str] = []
        refused: list[str] = []
        repeats = 0
        for position, name in enumerate(wanted):
            if position >= MAX_CALLS:
                refused.append(f"stopped after {MAX_CALLS} calls")
                break
            if name not in TOOLS:
                refused.append(f"'{str(name)[:24]}' is not a tool")
            elif name in calls:
                repeats += 1
                if repeats == 2:
                    refused.append(f"{name} asked for again and again, the wish list ends here")
                    break
                refused.append(f"{name} was called already")
            else:
                calls.append(name)
        forgotten = [t for t in TOOLS if t not in calls]
        if forgotten:
            refused.append(f"added because a plan needs them: {', '.join(forgotten)}")
        return calls + forgotten, refused

    def guarded(self, wanted: list) -> tuple[str, str, object]:
        calls, refused = self.guard(wanted)
        note = "; ".join(refused)
        return ("warn" if refused else "ok"), (note[0].upper() + note[1:] + "." if note else "All four tools, once each."), calls

    def read_log(self) -> tuple[str, str, object]:
        lines = self.store.lines(self.visit, self.line_count)
        raw, by = None, "Fixed rules, no model connected"
        if self.fault == "invented":
            raw, by = SCRIPTED_FACTS, "A scripted reply for this test"
        elif self.fault == "loop":
            by = "Fixed rules, because the model repeated itself"
        elif llm.connected():
            try:
                raw, by = llm.read(list(lines.values()), self.visit), "The model"
            except llm.ModelFailed as e:
                by = f"Fixed rules, because {e}"
        facts, dropped = [], []
        if raw is None:
            facts = [f for line in lines.values() for f in read_by_rules(line)]
        else:
            for item in raw[:60]:
                fact, why = check(item, lines)
                if fact:
                    facts.append(fact)
                else:
                    dropped.append(why)
        note = f"{by}: {len(facts)} facts."
        if dropped:
            note += f" {len(dropped)} refused by the check."
        return "warn" if dropped or by.startswith("Fixed rules, because") else "ok", note, {"by": by, "facts": [f.view() for f in facts], "dropped": dropped}

    def work(self) -> dict:
        wanted = self.step("order", "Decide which tools to call", self.order_of_tools)
        calls = self.step("guard", "Check the list of calls", lambda: self.guarded(wanted if isinstance(wanted, list) else []))
        names = {"shift_log": "Read the shift log", "fleet_status": "Ask the fleet system", "blast_schedule": "Ask the blast schedule",
                 "procedures": "Search the procedures"}
        for tool in calls:
            self.step(tool, names[tool], lambda tool=tool: self.use(tool))
        self.step("facts", "Turn log lines into facts", self.read_log)
        return conclude(self.store, self.run)


def conclude(store: Store, run: int) -> dict:
    """The part without a model: facts to situation, plan and checks. Done again when a person answers a line."""
    row = store.one("SELECT * FROM run WHERE id = ?", run)
    found = {s["key"]: s["output"] for s in store.steps(run)}
    lines = store.lines(row["visit"], row["lines"])
    state, open_lines = settle([Fact(**f) for f in found["facts"]["facts"]], lines, store.answers(row["visit"]))
    rules = {key: rule["value"] for key, rule in found["procedures"].items()}
    s, notes = planning.situation(row["now"], state, found["blast_schedule"], rules, found["fleet_status"])
    made = planning.make_plan(s)
    result = {
        "from": clock(s.now), "to": clock(s.end), "by": found["facts"]["by"], "dropped": found["facts"]["dropped"],
        "facts": [f.view() for f in state.values()], "open_lines": open_lines, "notes": notes,
        "closures": [{"road": c.road, "from": clock(max(c.start, s.now)), "to": clock(min(c.end, s.end)), "why": c.why} for c in s.closures],
        "rules": found["procedures"], "out": sorted(set(found["fleet_status"]) - s.trucks) + [u for u in SHOVELS if u not in s.shovels],
        "alternatives": planning.alternatives(s), "plan": None,
    }
    if made:
        plan, used = made
        moves = planning.moves(plan, s.positions)
        result["plan"] = {"assign": plan, "moves": moves, **planning.judge(used, plan), "needs": needed_role(len(moves), rules),
                          "by_choice": any(c.why == planning.CHOICE for c in used.closures)}
    return result


def needed_role(moved: int, rules: dict[str, int]) -> str:
    return "dispatcher" if moved <= rules["dispatcher_moves"] else "supervisor"
