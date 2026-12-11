"""Event runner. Time is simulated so retries show their delays without making anyone wait."""
from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field

from . import catalog

MAX_ATTEMPTS = 4
MAX_CHAIN = 3


class RateLimited(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after


class ProviderDown(Exception):
    pass


class WorkerDied(Exception):
    pass


@dataclass
class Provider:
    """The outside world (SMS, email, card processor). Drops a repeat of a key it has already accepted."""
    effects: dict[str, str] = field(default_factory=dict)
    rate_limit_hits: int = 0
    down: bool = False
    crash_after_next: bool = False

    def perform(self, key: str, action: str) -> str:
        if key in self.effects:
            return "already done"
        if action in ("send_sms", "send_email", "send_form", "offer_waitlist"):
            if self.down:
                raise ProviderDown
            if self.rate_limit_hits:
                self.rate_limit_hits -= 1
                raise RateLimited(30)
        self.effects[key] = action
        if self.crash_after_next:
            self.crash_after_next = False
            raise WorkerDied
        return "done"


@dataclass
class Step:
    action: dict
    text: str
    approval: str
    status: str = "pending"
    attempts: int = 0


@dataclass
class Run:
    id: str
    event: dict
    steps: list[Step]
    status: str = "running"
    clock: int = 0
    log: list[dict] = field(default_factory=list)

    def note(self, text: str, kind: str = "info") -> None:
        self.log.append({"t": self.clock, "kind": kind, "text": text})


class Engine:
    def __init__(self, rule: dict, provider: Provider | None = None):
        problems = catalog.validate(rule)
        if problems:
            raise ValueError(" ".join(problems))
        self.rule = rule
        self.provider = provider or Provider()
        self.runs: dict[str, Run] = {}

    def matches(self, event: dict) -> bool:
        if event["type"] != self.rule["trigger"]:
            return False
        for c in self.rule.get("conditions", []):
            have = event["data"].get(c["field"])
            if c["op"] == "is" and have != c["value"]:
                return False
            if c["op"] == "at_least" and not (isinstance(have, int | float) and have >= c["value"]):
                return False
        return True

    def deliver(self, event: dict, depth: int = 0) -> Run | None:
        if not self.matches(event):
            return None
        run_id = f"run-{event['id']}"
        if run_id in self.runs:
            run = self.runs[run_id]
            run.note(f"Event {event['id']} arrived again. Ignored: this rule already handled it.", "dedupe")
            return run
        described = catalog.describe(self.rule)["then"]
        run = Run(run_id, event, [Step(a, d["text"], d["approval"]) for a, d in zip(self.rule["actions"], described, strict=True)])
        self.runs[run_id] = run
        run.note(f"{catalog.TRIGGERS[event['type']]['label']} ({event['client']}). Rule matched.")
        self._advance(run, depth)
        return run

    def _advance(self, run: Run, depth: int = 0) -> None:
        run.status = "running"
        for i, step in enumerate(run.steps):
            if step.status in ("done", "declined"):
                continue
            if step.approval and step.status != "approved":
                step.status = "waiting"
                run.status = "needs_approval"
                run.note(f"Held for a person: '{step.text}' {step.approval}.", "hold")
                return
            if not self._attempt(run, i, step, depth):
                return
        run.status = "completed"
        run.note("Finished.", "ok")

    def _attempt(self, run: Run, i: int, step: Step, depth: int) -> bool:
        key = f"{run.id}:step{i}"
        tries = 0
        while tries < MAX_ATTEMPTS:
            tries += 1
            step.attempts += 1
            try:
                result = self.provider.perform(key, step.action["type"])
            except RateLimited as e:
                run.note(f"{step.text}: provider said slow down. Waiting {e.retry_after}s as asked.", "retry")
                run.clock += e.retry_after
            except ProviderDown:
                delay = 2 ** tries * 5
                run.note(f"{step.text}: provider error (try {tries} of {MAX_ATTEMPTS}).", "retry")
                if tries < MAX_ATTEMPTS:
                    run.clock += delay
            except WorkerDied:
                run.note(f"Worker crashed after '{step.text}' left, before it was saved.", "crash")
                run.clock += 60
                run.note("A new worker picked the run up and repeats the step with the same key.", "retry")
                tries -= 1
            else:
                step.status = "done"
                run.note(f"{step.text}: " + ("provider recognised the key, nothing sent twice." if result == "already done" else "done."),
                         "dedupe" if result == "already done" else "ok")
                self._chain(run, step, depth)
                return True
        step.status = "failed"
        run.status = "needs_attention"
        run.note(f"Gave up on '{step.text}'. Later steps are paused and the clinic is told.", "fail")
        return False

    def _chain(self, run: Run, step: Step, depth: int) -> None:
        if step.action["type"] != "add_tag" or self.rule["trigger"] != "tag.added":
            return
        event = {"id": f"{run.event['id']}+{depth + 1}", "type": "tag.added", "client": run.event["client"],
                 "data": {"tag": step.action["tag"]}}
        if not self.matches(event):
            return
        if depth + 1 >= MAX_CHAIN:
            run.note(f"Stopped a loop: this rule had triggered itself {MAX_CHAIN} times.", "fail")
            return
        run.note("The new tag triggers this rule again.", "info")
        self.deliver(event, depth + 1)

    def retry(self, run_id: str) -> Run:
        run = self.runs[run_id]
        if run.status != "needs_attention":
            raise ValueError("There is nothing to retry on this run.")
        self.provider.down = False
        run.clock += 600
        run.note("A person pressed Retry. Finished steps are not repeated.")
        for step in run.steps:
            if step.status == "failed":
                step.status = "approved" if step.approval else "pending"
        self._advance(run)
        return run

    def decide(self, run_id: str, approve: bool) -> Run:
        run = self.runs[run_id]
        waiting = next((s for s in run.steps if s.status == "waiting"), None)
        if run.status != "needs_approval" or not waiting:
            raise ValueError("Nothing on this run is waiting for approval.")
        waiting.status = "approved" if approve else "declined"
        run.note(f"A person {'approved' if approve else 'declined'} '{waiting.text}'.", "ok" if approve else "hold")
        self._advance(run)
        return run

    def view(self, run: Run) -> dict:
        done = [s.text for s in run.steps if s.status == "done"]
        stuck = next((s.text for s in run.steps if s.status in ("failed", "waiting")), "")
        name = run.event["client"]
        message = {
            "completed": f"Done for {name}.",
            "needs_attention": f"We could not finish this for {name}: '{stuck}' did not go through after {MAX_ATTEMPTS} tries. "
                               f"{'Already done: ' + '; '.join(done) + '. ' if done else ''}Nothing will be sent twice if you press Retry.",
            "needs_approval": f"Waiting for you: approve '{stuck}' for {name}?",
        }.get(run.status, "Running.")
        return {"id": run.id, "status": run.status, "message": message, "log": run.log,
                "steps": [asdict(s) for s in run.steps], "sent": len(self.provider.effects), "runs": len(self.runs)}


CLIENTS = ["Patient A (fictional)", "Patient B (fictional)", "Patient C (fictional)", "Patient D (fictional)"]

SCENARIOS = {
    "normal": "Everything works",
    "duplicate": "Same webhook delivered three times",
    "rate_limit": "Message provider rate limits us",
    "crash": "Worker crashes mid-step",
    "outage": "Message provider is down",
}


def sample_event(rule: dict) -> dict:
    """A fictional event that satisfies the rule, so every drafted rule can be tried."""
    data = {}
    for name, allowed in catalog.TRIGGERS[rule["trigger"]]["fields"].items():
        data[name] = 1 if allowed == "number" else allowed[0]
    for c in rule.get("conditions", []):
        data[c["field"]] = c["value"]
    return {"id": "evt-1001", "type": rule["trigger"], "client": CLIENTS[0], "data": data}


def start(rule: dict, scenario: str) -> tuple[Engine, Run]:
    if scenario not in SCENARIOS:
        raise ValueError("Unknown scenario.")
    provider = Provider(rate_limit_hits=2 if scenario == "rate_limit" else 0, down=scenario == "outage",
                        crash_after_next=scenario == "crash")
    engine = Engine(rule, provider)
    event = sample_event(rule)
    run = engine.deliver(event)
    assert run is not None
    if scenario == "duplicate":
        engine.deliver(event)
        engine.deliver(event)
    return engine, run


def dry_run(rule: dict, n: int = 200) -> dict:
    """Replay a month of made-up events so the builder sees the blast radius before switching a rule on."""
    engine = Engine(rule)
    rng = random.Random(7)
    kinds = list(catalog.TRIGGERS)
    matched = 0
    for _ in range(n):
        kind = rng.choice(kinds)
        data = {name: rng.randint(1, 30 if name == "score" else 400 if name == "amount" else 4) if allowed == "number"
                else rng.choice(allowed) for name, allowed in catalog.TRIGGERS[kind]["fields"].items()}
        matched += engine.matches({"type": kind, "data": data})
    actions = catalog.describe(rule)["then"]
    return {"events": n, "matched": matched, "actions": matched * len(actions),
            "approvals": matched * sum(bool(a["approval"]) for a in actions)}
