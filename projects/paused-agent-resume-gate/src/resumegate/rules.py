"""Decide what may happen to one tool call when a paused or killed agent run comes back.

Pure: no clock, no database. The worker, the screen and "check your own run" all use `decide`.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Tool:
    name: str
    dedupes_by_key: bool = False
    key_hours: float = 0
    lookup: bool = False
    settle_minutes: float = 0


@dataclass(frozen=True)
class Approval:
    call: dict
    at: str
    valid_hours: float


@dataclass(frozen=True)
class Lookup:
    result: str  # found or missing
    at: str


@dataclass(frozen=True)
class Attempt:
    at: str
    lookup: Lookup | None = None


@dataclass(frozen=True)
class Action:
    approval: Approval | None
    current_call: dict | None
    attempt: Attempt | None = None
    receipt: str | None = None
    parent: str = "none"  # none, open, done or closed
    why_none: str = ""


@dataclass(frozen=True)
class Decision:
    verdict: str
    reason: str
    differences: list[str] = field(default_factory=list)


WORKER_CAN_ACT = {"send", "resend_same_key", "look_up", "adopt", "withdraw"}
NEEDS_PERSON = {"ask_person", "reapprove"}


def _t(s: str) -> datetime:
    return datetime.fromisoformat(s)


def differences(approved: dict, current: dict) -> list[str]:
    return [f"{k}: {approved.get(k)} to {current.get(k)}"
            for k in sorted(approved.keys() | current.keys()) if approved.get(k) != current.get(k)]


def approval_gap(a: Action, now: str) -> str:
    """Why the approval does not cover the call as it would be made now. Empty when it does."""
    if a.approval is None:
        return "Nobody has approved this call"
    if a.current_call is None:
        return a.why_none or "The call is no longer owed"
    if _t(now) >= _t(a.approval.at) + timedelta(hours=a.approval.valid_hours):
        return f"The approval was valid for {a.approval.valid_hours:g} hours and has ended"
    diff = differences(a.approval.call, a.current_call)
    return f"The call changed since it was approved ({'; '.join(diff)})" if diff else ""


def decide(a: Action, tool: Tool, now: str) -> Decision:
    if a.receipt:
        return Decision("done", "A receipt is in the journal")
    gap = approval_gap(a, now)

    if a.attempt:
        age = _t(now) - _t(a.attempt.at)
        if tool.lookup:
            found = a.attempt.lookup
            settle = timedelta(minutes=tool.settle_minutes)
            if found is None:
                return Decision("look_up", "The call left but no receipt was saved. This tool can be asked by reference")
            if found.result == "found":
                return Decision("adopt", "The tool has this call. Save its receipt, do not send again")
            # A lookup made too early proves nothing: the call may still have been on its way.
            if _t(found.at) - _t(a.attempt.at) < settle:
                if age < settle:
                    return Decision("wait", f"The tool does not show the call yet, and it can take "
                                            f"{tool.settle_minutes:g} minutes to land")
                return Decision("look_up", "The first lookup was too early to count. Ask the tool again")
        elif not tool.dedupes_by_key:
            return Decision("ask_person", "The call left but no receipt was saved. This tool has no repeat protection "
                                          "and cannot be asked, so a retry could pay twice")
        elif age >= timedelta(hours=tool.key_hours):
            return Decision("ask_person", f"The call left but no receipt was saved. The tool forgets keys after "
                                          f"{tool.key_hours:g} hours, so the same key no longer stops a repeat")
        elif gap:
            return Decision("ask_person", f"The call left but no receipt was saved. {gap}, so a resend could make "
                                          "a call nobody approved")
        else:
            return Decision("resend_same_key", "The call left but no receipt was saved. The tool still knows the key, "
                                               "so sending it again returns the first receipt or makes the call once")

    if a.parent == "closed":
        return Decision("withdraw", "The action it depends on will not happen")
    if a.parent == "open":
        return Decision("blocked", "Waits for the action it depends on")
    if a.current_call is None:
        return Decision("withdraw", a.why_none or "The call is no longer owed")
    if gap:
        diff = differences(a.approval.call, a.current_call) if a.approval else []
        return Decision("reapprove", gap, diff)
    return Decision("send", "Never sent, and the approval still covers this exact call")
