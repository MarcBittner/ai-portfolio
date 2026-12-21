"""Request intake: free text in, a validated ticket out. Every step is a span in the trace."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field

from . import model as M
from .data import CATEGORIES, DIRECTORY, PRIORITIES

OBJ = re.compile(r"\{.*\}", re.S)
TIMEOUT_MS = 3000


@dataclass(frozen=True)
class Config:
    name: str = "custom"
    lenient_parse: bool = True
    validate: bool = True
    verify_employee: bool = True
    retries: int = 2
    repair: bool = True
    fallback: bool = True
    breaker: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


PRESETS = {
    "naive": Config("naive", lenient_parse=False, validate=False, verify_employee=False, retries=0, repair=False, fallback=False, breaker=False),
    "validated": Config("validated", fallback=False, breaker=False),
    "resilient": Config("resilient"),
}


@dataclass
class Breaker:
    threshold: int = 3
    cooldown: int = 4
    fails: int = 0
    open_for: int = 0

    def allow(self) -> bool:
        if self.open_for > 0:
            self.open_for -= 1
            return False
        return True

    def record(self, ok: bool) -> None:
        self.fails = 0 if ok else self.fails + 1
        if self.fails >= self.threshold:
            self.open_for, self.fails = self.cooldown, 0


@dataclass
class Result:
    ok: bool
    ticket: dict | None
    served_by: str
    attempts: int
    spans: list = field(default_factory=list)
    latency_ms: int = 0
    cost: float = 0.0
    error: str = ""


def lookup_employee(email: str) -> dict | None:
    name = DIRECTORY.get(email.lower())
    return {"email": email.lower(), "name": name} if name else None


def check(obj: object, cfg: Config) -> str:
    if not isinstance(obj, dict):
        return "not an object"
    if not cfg.validate:
        return ""
    if obj.get("category") not in CATEGORIES:
        return f"category {obj.get('category')!r} is not one of {', '.join(CATEGORIES)}"
    if obj.get("priority") not in PRIORITIES:
        return f"priority {obj.get('priority')!r} is not p1, p2 or p3"
    if cfg.verify_employee and lookup_employee(str(obj.get("employee_email", ""))) is None:
        return f"tool lookup_employee found no one for {obj.get('employee_email')!r}"
    return ""


def parse(raw: str, cfg: Config):
    try:
        return json.loads(raw), ""
    except ValueError:
        if cfg.lenient_parse:
            m = OBJ.search(raw)
            if m:
                try:
                    return json.loads(m.group(0)), "extracted JSON from surrounding text"
                except ValueError:
                    pass
        return None, "output is not valid JSON"


def run(prompt: str, text: str, key: str, cfg: Config, breaker: Breaker | None = None, outage: bool = False) -> Result:
    res = Result(False, None, "", 0)
    plan = [("primary", 1 + cfg.retries)]
    if cfg.fallback:
        plan.append(("fallback", 1 + (1 if cfg.retries else 0)))
    skip_primary = bool(cfg.breaker and breaker and not breaker.allow())
    if skip_primary:
        res.spans.append({"step": "breaker", "status": "open", "ms": 0, "detail": "primary skipped: circuit open after repeated failures"})
    last_err = ""
    for name, tries in plan:
        if name == "primary" and skip_primary:
            continue
        for attempt in range(1, tries + 1):
            res.attempts += 1
            repair = bool(cfg.repair and last_err and attempt > 1)
            label = f"{name} #{attempt}" + (" (repair prompt)" if repair else "")
            try:
                r = M.call(name, prompt, text, key, attempt, repair, outage)
            except M.ModelTimeout as e:
                res.latency_ms += TIMEOUT_MS
                last_err = str(e)
                res.spans.append({"step": label, "status": "timeout", "ms": TIMEOUT_MS, "detail": last_err})
                continue
            res.latency_ms += r["latency_ms"]
            res.cost += r["cost"]
            obj, note = parse(r["text"], cfg)
            err = note if obj is None else check(obj, cfg)
            span = {"step": label, "ms": r["latency_ms"], "tokens": r["tokens_in"] + r["tokens_out"], "status": "ok" if not err else "rejected", "detail": note or "parsed"}
            if err:
                span["detail"] = err
                last_err = err
            res.spans.append(span)
            if not err:
                if cfg.verify_employee:
                    who = lookup_employee(str(obj.get("employee_email", "")))
                    res.spans.append({"step": "tool lookup_employee", "status": "ok" if who else "no match", "ms": 4, "detail": who["name"] if who else "not in directory"})
                res.ok, res.ticket, res.served_by = True, obj, name
                if name == "primary" and breaker:
                    breaker.record(True)
                return res
        if name == "primary" and breaker:
            breaker.record(False)
    res.error = last_err or "no attempt made"
    res.served_by = "none"
    return res
