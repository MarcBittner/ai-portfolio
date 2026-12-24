"""A scripted return call against a simulated order system that fails on cue. Time is simulated."""
from dataclasses import dataclass, field

ORDER = "R-20417"
AMOUNT = "$84.00"
TIMEOUT_S, OK_S = 2.0, 0.4

POLICIES = {"retry": "Retry on timeout", "check": "Read back, then retry", "keyed": "Same key, read back, else hand off"}
FAULTS = {
    "none": "Nothing breaks",
    "lost_reply": "Write succeeds, reply is lost",
    "never_arrived": "Request never arrives",
    "late_commit": "Reply lost, write lands late",
    "outage": "Write succeeds, then system goes down",
}
WRITE_STEPS = ["create_return_label", "issue_refund", "send_confirmation_text"]
THING = {"create_return_label": "the return label", "issue_refund": "the refund",
         "send_confirmation_text": "the confirmation text"}
DONE_LINE = {"create_return_label": "Your return label is ready.",
             "issue_refund": f"Your refund of {AMOUNT} is on its way back to your card.",
             "send_confirmation_text": "I've texted you the confirmation."}


class Timeout(Exception):
    pass


class StillDown(Exception):
    pass


class OrderSystem:
    def __init__(self, fault: str, fault_step: str):
        self.fault, self.fault_step = fault, fault_step
        self.records: list[dict] = []
        self.queued: list[dict] = []
        self.down = self.fired = False

    def write(self, step: str, key: str | None) -> None:
        if self.down:
            raise Timeout
        if self.holds(key):
            return
        record = {"step": step, "key": key}
        if step == self.fault_step and self.fault != "none" and not self.fired:
            self.fired = True
            if self.fault == "late_commit":
                self.queued.append(record)
            elif self.fault != "never_arrived":
                self.records.append(record)
            self.down = self.fault == "outage"
            raise Timeout
        self.records.append(record)

    def holds(self, key: str | None) -> bool:
        return key is not None and any(r["key"] == key for r in self.records)

    def lookup(self, step: str) -> bool:
        if self.down:
            raise Timeout
        return any(r["step"] == step for r in self.records)

    def settle(self) -> list[tuple[str, bool]]:
        """Deliver delayed requests. Returns each step and whether it was written."""
        landed = []
        for record in self.queued:
            written = not self.holds(record["key"])
            if written:
                self.records.append(record)
            landed.append((record["step"], written))
        self.queued = []
        return landed

    def count(self, step: str) -> int:
        return sum(r["step"] == step for r in self.records)


def rule_line(confirmed: bool, default: str) -> tuple[str, str, str]:
    return default, "rule", "No model is connected"


@dataclass
class Call:
    policy: str
    system: OrderSystem
    say_refund: object = rule_line
    events: list[dict] = field(default_factory=list)
    clock: float = 0.0
    silence: float = 0.0
    worst_silence: float = 0.0
    pending: str | None = None
    line_source: str = "none"
    line_note: str = "The agent did not get to the refund on this call"
    ended: bool = False

    def log(self, kind: str, text: str, **extra) -> None:
        self.events.append({"t": round(self.clock, 1), "kind": kind, "text": text, "after": self.ended, **extra})

    def caller(self, text: str) -> None:
        self.silence = 0.0
        self.log("caller", text)

    def agent(self, text: str, **extra) -> None:
        self.silence = 0.0
        self.log("agent", text, **extra)

    def tool(self, name: str, result: str, seconds: float, failed: bool = False) -> None:
        if not self.ended:
            self.clock += seconds
            self.silence += seconds
            self.worst_silence = max(self.worst_silence, self.silence)
        self.log("tool", f"{name}: {result}", failed=failed)

    def longest_silence(self) -> float:
        return round(self.worst_silence, 1)

    def claim(self, step: str, claim: str, default: str) -> None:
        if step == "issue_refund" and claim == "not_done":
            self.line_source, self.line_note = "rule", "This rule's failure line is never sent to a model"
        elif step == "issue_refund":
            default, self.line_source, self.line_note = self.say_refund(claim == "done", default)
        self.agent(default, step=step, claim=claim)

    def attempt(self, step: str, key: str | None) -> bool:
        try:
            self.system.write(step, key)
        except Timeout:
            self.tool(step, "no reply after 2 s", TIMEOUT_S, failed=True)
            return False
        self.tool(step, "ok" + (f", key {key}" if key else ""), OK_S)
        return True

    def read_back(self, step: str) -> bool:
        try:
            found = self.system.lookup(step)
        except Timeout:
            self.tool(f"read back {step}", "no reply after 2 s", TIMEOUT_S, failed=True)
            return False
        self.tool(f"read back {step}", "found" if found else "nothing there", OK_S)
        return found

    def write(self, step: str) -> bool:
        if self.policy == "retry":
            ok = any(self.attempt(step, None) for _ in range(3))
        else:
            key = f"{ORDER}:{step}" if self.policy == "keyed" else None
            ok = self.attempt(step, key)
            if not ok:
                self.agent("One moment, I'm checking that went through.")
                ok = self.read_back(step)
            if not ok:
                self.agent("Still with you.")
                ok = self.attempt(step, key)
            if not ok:
                self.agent("Thanks for holding.")
                ok = self.read_back(step)
        if ok:
            self.claim(step, "done", DONE_LINE[step])
        elif self.policy == "keyed":
            self.pending = step
            self.claim(step, "unconfirmed",
                       f"I can't confirm {THING[step]} yet, so I won't say it's done. "
                       "I've passed it to a person with everything on file. You don't need to call back.")
            self.log("system", f"Handed to a person: {THING[step]} on order {ORDER} is unconfirmed")
        else:
            self.claim(step, "not_done", f"Sorry, {THING[step]} didn't go through. Please call us back.")
        return ok

    def verdict(self) -> dict:
        untrue, duplicates = [], []
        for step in WRITE_STEPS:
            count = self.system.count(step)
            if count > 1:
                duplicates.append(step)
            claims = [e["claim"] for e in self.events if e.get("step") == step]
            if claims and ((claims[-1] == "done" and count == 0) or (claims[-1] == "not_done" and count > 0)):
                untrue.append(step)
        return {"duplicates": duplicates, "untrue": untrue, "open": self.pending}


def run_call(policy: str, fault: str, fault_step: str, say_refund=rule_line) -> Call:
    call = Call(policy, OrderSystem(fault, fault_step), say_refund)
    call.caller(f"I want to send back order {ORDER} and get my money back.")
    call.tool("verify_caller", "matched", OK_S)
    call.tool("find_order", f"{ORDER}, one item, {AMOUNT}", OK_S)
    call.agent(f"I found it: one item, {AMOUNT}. I'll set up the return and the refund now.")
    call.caller("Yes, please.")
    for step in WRITE_STEPS:
        if not call.write(step):
            break
    call.ended = True
    for step, written in call.system.settle():
        call.log("system", f"The delayed {step} request arrived " + "and was written as well" if written else
                 f"The delayed {step} request arrived. The order system had that key and refused it")
    return call


def reconcile(call: Call, order_system_up: bool) -> None:
    """Finish a handed-off call: look before writing, and write only with the original key."""
    if not order_system_up:
        raise StillDown
    call.system.down = False
    call.system.settle()
    call.log("system", "Order system is back. Reconciling the handed-off call.")
    for step in WRITE_STEPS[WRITE_STEPS.index(call.pending):]:
        call.pending = step
        if call.system.lookup(step):
            call.tool(f"read back {step}", "found, not sent again", OK_S)
        elif not call.attempt(step, f"{ORDER}:{step}"):
            raise StillDown
        call.agent("Follow-up to the caller: " + DONE_LINE[step], step=step, claim="done")
    call.pending = None


def release_check() -> list[dict]:
    cases = [("none", "issue_refund")] + [(f, s) for f in FAULTS if f != "none" for s in WRITE_STEPS]
    rows = []
    for policy, label in POLICIES.items():
        calls = [run_call(policy, f, s) for f, s in cases]
        verdicts = [c.verdict() for c in calls]
        row = {"policy": policy, "label": label, "calls": len(calls),
               "paid_twice": sum("issue_refund" in v["duplicates"] for v in verdicts),
               "other_duplicates": sum(bool(set(v["duplicates"]) - {"issue_refund"}) for v in verdicts),
               "untrue": sum(bool(v["untrue"]) for v in verdicts),
               "handed_off": sum(v["open"] is not None for v in verdicts),
               "longest_silence": max(c.longest_silence() for c in calls)}
        row["ship"] = not (row["paid_twice"] or row["other_duplicates"] or row["untrue"])
        rows.append(row)
    return rows
