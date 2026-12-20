"""Append-only event log with idempotent intake and staged consumers.

Raw free text is redacted at intake, before the first event is written. Each stage reads one event type and appends the next, so a stage can be replayed,
scaled or replaced without touching the others.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

SSN = re.compile(r"\b(\d{3})-(\d{2})-(\d{4})\b")
PHONE = re.compile(r"\b\(?\d{3}\)?[ -]\d{3}-\d{4}\b")
MEMBER = re.compile(r"\b\d{10,16}\b")
DOB = re.compile(r"\b(19|20)\d{2}-\d{2}-\d{2}\b")


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return total % 10 == 0


def ssn_ok(area: str, group: str, serial: str) -> bool:
    return area not in ("000", "666") and not area.startswith("9") and group != "00" and serial != "0000"


def redact(text: str) -> tuple[str, list[dict]]:
    """Return redacted text and findings that carry kind and offset, never the value."""
    findings: list[dict] = []
    spans: list[tuple[int, int, str]] = []
    for m in SSN.finditer(text):
        if ssn_ok(*m.groups()):
            spans.append((m.start(), m.end(), "SSN"))
    for m in MEMBER.finditer(text):
        if luhn_ok(m.group()):
            spans.append((m.start(), m.end(), "MEMBER_ID"))
    for m in PHONE.finditer(text):
        spans.append((m.start(), m.end(), "PHONE"))
    for m in DOB.finditer(text):
        spans.append((m.start(), m.end(), "DOB"))
    spans.sort()
    out, pos, last_end = [], 0, 0
    for s, e, kind in spans:
        if s < last_end:
            continue
        out.append(text[pos:s])
        out.append(f"[{kind}]")
        findings.append({"kind": kind, "offset": s, "length": e - s})
        pos = last_end = e
    out.append(text[pos:])
    return "".join(out), findings


PROGRAMS = {
    "home-delivered-meals": "Home-delivered meals",
    "non-emergency-transport": "Non-emergency medical transport",
    "in-home-care": "In-home personal care",
    "care-management": "Complex care management",
}


def evaluate(age: int, income_pct_fpl: int, conditions: int, mobility_limited: bool) -> list[dict]:
    """Rules are data-light on purpose: each decision carries the rule that produced it."""
    out = []
    if age >= 60 and income_pct_fpl <= 200:
        out.append({"program": "home-delivered-meals", "rule": "age>=60 and income<=200% FPL"})
    if mobility_limited:
        out.append({"program": "non-emergency-transport", "rule": "mobility limitation reported"})
    if age >= 65 and (conditions >= 2 or mobility_limited):
        out.append({"program": "in-home-care", "rule": "age>=65 and (2+ conditions or mobility limited)"})
    if conditions >= 3:
        out.append({"program": "care-management", "rule": "3+ chronic conditions"})
    return out


@dataclass
class Event:
    seq: int
    type: str
    referral_id: str
    ts: float
    data: dict


@dataclass
class Pipeline:
    events: list[Event] = field(default_factory=list)
    referrals: dict[str, dict] = field(default_factory=dict)
    by_key: dict[str, str] = field(default_factory=dict)
    dead_letters: list[dict] = field(default_factory=list)
    failures_left: dict[str, int] = field(default_factory=dict)
    pending: list[Event] = field(default_factory=list)

    def emit(self, type_: str, rid: str, data: dict) -> Event:
        ev = Event(len(self.events) + 1, type_, rid, time.time(), data)
        self.events.append(ev)
        self.pending.append(ev)
        return ev

    def submit(self, key: str, payload: dict) -> tuple[str, bool]:
        if key in self.by_key:
            return self.by_key[key], False
        rid = f"R-{len(self.referrals) + 1:04d}"
        self.by_key[key] = rid
        self.referrals[rid] = {"id": rid, "status": "received", "attempts": 0}
        if payload.get("simulate_fault"):
            self.failures_left[rid] = 1
        safe, findings = redact(payload.get("notes", ""))
        payload = {**payload, "notes": safe, "findings": findings}
        self.emit("ReferralReceived", rid, payload)
        return rid, True

    def drain(self) -> int:
        n = 0
        while self.pending:
            ev = self.pending.pop(0)
            n += 1
            self._handle(ev)
        return n

    def _handle(self, ev: Event) -> None:
        r = self.referrals[ev.referral_id]
        try:
            if ev.type == "ReferralReceived":
                self._redact_stage(ev, r)
            elif ev.type == "ReferralRedacted":
                self._eligibility_stage(ev, r)
            elif ev.type == "EligibilityEvaluated":
                self._route_stage(ev, r)
        except Exception as exc:
            r["attempts"] += 1
            if r["attempts"] < 3:
                self.emit("StageRetried", ev.referral_id, {"stage": ev.type, "error": str(exc)})
                self.pending.append(ev)
            else:
                r["status"] = "dead-lettered"
                self.dead_letters.append({"referral_id": ev.referral_id, "stage": ev.type, "error": str(exc)})
                self.emit("DeadLettered", ev.referral_id, {"stage": ev.type, "error": str(exc)})

    def _redact_stage(self, ev: Event, r: dict) -> None:
        if self.failures_left.get(ev.referral_id, 0) > 0:
            self.failures_left[ev.referral_id] -= 1
            raise RuntimeError("downstream timeout (simulated)")
        p = ev.data
        r.update(status="redacted", notes=p["notes"], age=p["age"], findings=p["findings"])
        self.emit("ReferralRedacted", ev.referral_id, {
            "findings": p["findings"], "age": p["age"], "income_pct_fpl": p["income_pct_fpl"],
            "conditions": p["conditions"], "mobility_limited": p["mobility_limited"],
            "safe_notes": p["notes"]})

    def _eligibility_stage(self, ev: Event, r: dict) -> None:
        d = ev.data
        decisions = evaluate(d["age"], d["income_pct_fpl"], d["conditions"], d["mobility_limited"])
        r.update(status="evaluated", decisions=decisions)
        self.emit("EligibilityEvaluated", ev.referral_id, {"decisions": decisions})

    def _route_stage(self, ev: Event, r: dict) -> None:
        decisions = ev.data["decisions"]
        if decisions:
            tasks = [{"program": d["program"], "queue": PROGRAMS[d["program"]], "due_in_days": 2}
                     for d in decisions]
            r.update(status="routed", tasks=tasks)
            self.emit("TasksRouted", ev.referral_id, {"tasks": tasks})
        else:
            r.update(status="needs-review", tasks=[])
            self.emit("SentToHumanReview", ev.referral_id, {"reason": "no program matched"})

    def replay(self) -> dict:
        """Rebuild referral statuses from the log alone, proving the log is the source of truth."""
        status: dict[str, str] = {}
        final = {"TasksRouted": "routed", "SentToHumanReview": "needs-review", "DeadLettered": "dead-lettered",
                 "ReferralRedacted": "redacted", "EligibilityEvaluated": "evaluated",
                 "ReferralReceived": "received"}
        for ev in self.events:
            if ev.type in final:
                status[ev.referral_id] = final[ev.type]
        return status

    def metrics(self) -> dict:
        counts: dict[str, int] = {}
        for ev in self.events:
            counts[ev.type] = counts.get(ev.type, 0) + 1
        return {"events": len(self.events), "referrals": len(self.referrals),
                "dead_letters": len(self.dead_letters), "by_type": counts}
