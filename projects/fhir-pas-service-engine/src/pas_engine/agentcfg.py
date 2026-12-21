"""Agent configuration and its path to production: schema validation, an eval gate, deploy checks,
revisions and rollback, and the production request path."""
from __future__ import annotations

import copy
import re
import time

from pas_engine.engines import SYSTEM_PROMPT, USER_TEMPLATE, SyncLetterEngine
from pas_engine.pas import parse_claim_response, sample_response

TOOL_REGISTRY = {
    "pas.parse_claim_response": "read a payer ClaimResponse bundle into a normalized decision",
    "phi.redact": "strip patient identifiers before any model call",
    "guardrail.structured_output": "validate the model's JSON and decision consistency",
    "letter.render": "render the decision notice template from facts",
    "bus.publish": "publish the decision event on the enterprise service bus",
}
KNOWN_ENGINES = {"sync-letter", "async-triage"}
KNOWN_ROUTES = {"/api/engine/letter", "/api/engine/triage"}
EVAL_CASES = ("approved", "partial", "denied", "pended")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def default_config(version: str = "1.1.0") -> dict:
    return {
        "name": "prior-auth-letter-agent",
        "version": version,
        "engine": "sync-letter",
        "binding": {"topic_in": "pas.decision", "route": "/api/engine/letter", "deadline_ms": 12000},
        "model": {"gateway": "shared", "max_tokens": 160, "structured_output": True},
        "prompt": {"system": SYSTEM_PROMPT, "user_template": USER_TEMPLATE},
        "tools": ["pas.parse_claim_response", "phi.redact", "guardrail.structured_output", "letter.render"],
        "guardrails": {"redact_phi": True, "require_json_schema": True, "forbid_digits": True,
                       "decision_consistency": True},
        "eval": {"min_pass_rate": 1.0, "cases": ["approved", "denied", "pended"]},
        "slo": {"deadline_ms": 12000, "max_fallback_rate": 0.25, "max_guardrail_rejects": 0},
    }


def broken_config(version: str = "1.2.0") -> dict:
    cfg = default_config(version)
    cfg["binding"]["route"] = "/api/engine/unknown"
    cfg["prompt"]["system"] = ""
    cfg["tools"].append("shell.exec")
    cfg["guardrails"]["redact_phi"] = False
    cfg["slo"]["deadline_ms"] = 0
    return cfg


def validate_config(cfg: dict) -> list[dict]:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "pass": bool(ok), "detail": str(detail)})

    name = str(cfg.get("name") or "")
    add("name is a slug", bool(re.fullmatch(r"[a-z0-9][a-z0-9-]{2,60}", name)), name)
    version = str(cfg.get("version") or "")
    add("version is semantic (x.y.z)", bool(re.fullmatch(r"\d+\.\d+\.\d+", version)), version)
    add("engine is a known service engine", cfg.get("engine") in KNOWN_ENGINES, cfg.get("engine"))
    binding = cfg.get("binding") or {}
    add("binding route exists", binding.get("route") in KNOWN_ROUTES, binding.get("route"))
    dl = binding.get("deadline_ms")
    add("binding deadline is positive", isinstance(dl, int) and dl > 0, dl)
    model = cfg.get("model") or {}
    mt = model.get("max_tokens")
    add("model max_tokens is 1..2000", isinstance(mt, int) and 1 <= mt <= 2000, mt)
    add("model uses structured output", model.get("structured_output") is True, model.get("structured_output"))
    prompt = cfg.get("prompt") or {}
    system = str(prompt.get("system") or "")
    add("prompt.system is set", len(system.strip()) >= 20, f"{len(system.strip())} chars")
    template = str(prompt.get("user_template") or "")
    add("prompt template binds status and service",
        "{status}" in template and "{service}" in template, template[:80])
    tools = cfg.get("tools")
    add("tools are registered",
        isinstance(tools, list) and bool(tools) and all(t in TOOL_REGISTRY for t in tools),
        f"unknown: {[t for t in (tools or []) if t not in TOOL_REGISTRY]}")
    guardrails = cfg.get("guardrails") or {}
    add("guardrail: PHI is redacted before the model",
        guardrails.get("redact_phi") is True, guardrails.get("redact_phi"))
    add("guardrail: JSON schema required",
        guardrails.get("require_json_schema") is True, guardrails.get("require_json_schema"))
    add("guardrail: long numbers forbidden in model text",
        guardrails.get("forbid_digits") is True, guardrails.get("forbid_digits"))
    add("guardrail: decision consistency check on",
        guardrails.get("decision_consistency") is True, guardrails.get("decision_consistency"))
    ev = cfg.get("eval") or {}
    mpr = ev.get("min_pass_rate")
    add("eval min_pass_rate is 0..1", isinstance(mpr, (int, float)) and 0 < mpr <= 1, mpr)
    cases = ev.get("cases")
    add("eval cases are labelled decision classes",
        isinstance(cases, list) and bool(cases) and all(c in EVAL_CASES for c in cases), cases)
    slo = cfg.get("slo") or {}
    sd = slo.get("deadline_ms")
    add("SLO deadline is 1..30000 ms", isinstance(sd, int) and 0 < sd <= 30000, sd)
    mfr = slo.get("max_fallback_rate")
    add("SLO max deterministic rate is 0..1", isinstance(mfr, (int, float)) and 0 <= mfr <= 1, mfr)
    mg = slo.get("max_guardrail_rejects")
    add("SLO max guardrail rejects is a whole number", isinstance(mg, int) and mg >= 0, mg)
    return checks


def run_eval_gate(cfg: dict, engine: SyncLetterEngine) -> dict:
    """Run the labelled decision classes through the offline pipeline and check the notice facts."""
    cases = []
    for name in (cfg.get("eval") or {}).get("cases") or []:
        decision = parse_claim_response(sample_response(name))["decision"]
        out = engine.generate(decision, config=cfg, offline_only=True, record_metrics=False)
        letter_text = out["letter"]["body"]
        member_id = decision["patient"]["member_id"]
        redacted = str(out["redacted_for_model"])
        checks = [
            {"name": "decision class matches", "pass": decision["status"] == name, "detail": decision["status"]},
            {"name": "member id rendered from facts", "pass": member_id in letter_text, "detail": member_id},
            {"name": "request id rendered from facts", "pass": decision["request_id"] in letter_text,
             "detail": decision["request_id"]},
            {"name": "status title rendered", "pass": out["letter"]["status_title"] == decision["status_title"],
             "detail": out["letter"]["status_title"]},
            {"name": "authorization reference rendered when issued",
             "pass": (decision["auth_reference"] in letter_text) if decision.get("auth_reference")
             else ("not issued" in letter_text),
             "detail": decision.get("auth_reference") or "not issued"},
            {"name": "PHI not sent to model",
             "pass": not any(tok and tok in redacted for tok in
                             (member_id, decision["patient"]["name"], decision["request_id"])),
             "detail": "redacted payload carries status, service and reason only"},
            {"name": "guardrail passed", "pass": out["guardrail"]["pass"],
             "detail": "; ".join(out["guardrail"]["problems"]) or "no problems"},
        ]
        cases.append({"case": name, "pass": all(c["pass"] for c in checks), "checks": checks})
    n = len(cases)
    rate = round(sum(1 for c in cases if c["pass"]) / n, 3) if n else 0.0
    threshold = (cfg.get("eval") or {}).get("min_pass_rate", 1.0)
    return {"pass": n > 0 and rate >= threshold, "pass_rate": rate, "threshold": threshold, "cases": cases}


class AgentLifecycle:
    """A candidate configuration moves draft -> validated -> staged -> production, with revisions."""

    def __init__(self) -> None:
        self.state = "draft"
        self.proposed = default_config("1.1.0")
        self.validation: dict | None = None
        self.eval_report: dict | None = None
        self.deploy: dict | None = None
        self.history: list[dict] = []
        self.events: list[dict] = []
        self._rev = 0
        self._seed_baseline()

    def _seed_baseline(self) -> None:
        base = default_config("1.0.0")
        base["model"]["max_tokens"] = 120
        self._rev = 1
        self.history = [{"revision": 1, "version": "1.0.0", "action": "seeded",
                         "at": "2026-12-19T09:00:00Z", "config": base}]
        self.events = [{"at": "2026-12-19T09:00:00Z", "step": "production", "ok": True,
                        "detail": "revision 1 (v1.0.0) was already serving traffic"}]

    def active(self) -> dict | None:
        return self.history[-1] if self.history else None

    def _event(self, step: str, ok: bool, detail: str) -> dict:
        ev = {"at": _now(), "step": step, "ok": bool(ok), "detail": detail}
        self.events.append(ev)
        return ev

    def reset(self) -> dict:
        self.__init__()
        return self.state_view()

    def load_broken(self) -> dict:
        self.proposed = broken_config("1.2.0")
        self.state = "draft"
        self.validation = None
        self.eval_report = None
        self.deploy = None
        self._event("load", False, "loaded a candidate config that is expected to fail validation")
        return self.state_view()

    def validate(self) -> dict:
        checks = validate_config(self.proposed)
        ok = all(c["pass"] for c in checks)
        self.validation = {"pass": ok, "checks": checks}
        if ok:
            self.state = "validated"
            self._event("validate", True, f"configuration v{self.proposed['version']} passed {len(checks)} checks")
        else:
            self.state = "draft"
            bad = [c["name"] for c in checks if not c["pass"]]
            self._event("validate", False,
                        f"configuration rejected: {len(bad)} failed check(s): {', '.join(bad[:4])}")
            self.eval_report = None
            self.deploy = None
        return {"ok": ok, "state": self.state, "validation": self.validation, "events": self.events[-1:]}

    def stage(self, engine: SyncLetterEngine) -> dict:
        if self.state != "validated":
            return {"ok": False, "state": self.state, "error": "validate the configuration before the eval gate"}
        report = run_eval_gate(self.proposed, engine)
        self.eval_report = report
        if report["pass"]:
            self.state = "staged"
            self._event("eval_gate", True,
                        f"eval pass rate {report['pass_rate']:.0%} across {len(report['cases'])} labelled cases "
                        f"(threshold {report['threshold']:.0%})")
        else:
            self._event("eval_gate", False,
                        f"eval pass rate {report['pass_rate']:.0%} below threshold {report['threshold']:.0%}")
        return {"ok": report["pass"], "state": self.state, "eval": report, "events": self.events[-1:]}

    def promote(self, engine: SyncLetterEngine) -> dict:
        if self.state != "staged":
            return {"ok": False, "state": self.state, "error": "run validation and the eval gate before promoting"}
        active = self.active()
        if active and active["version"] == self.proposed["version"]:
            return {"ok": False, "state": self.state,
                    "error": f"version {self.proposed['version']} is already the active production revision"}
        checks = []
        checks.append({"name": "config validated and staged", "pass": True,
                       "detail": f"eval {self.eval_report['pass_rate']:.0%}"})
        route = (self.proposed.get("binding") or {}).get("route")
        checks.append({"name": "service engine route bound", "pass": route in KNOWN_ROUTES, "detail": str(route)})
        dec = parse_claim_response(sample_response("approved"))["decision"]
        out = engine.generate(dec, config=self.proposed, offline_only=True, record_metrics=False)
        smoke_ok = bool(out["letter"]["subject"]) and dec["patient"]["member_id"] in out["letter"]["body"] \
            and out["guardrail"]["pass"]
        checks.append({"name": "smoke request renders a decision notice", "pass": smoke_ok,
                       "detail": f"{len(out['letter']['body'])} chars rendered from the offline pipeline"})
        canary_fail = []
        for name in EVAL_CASES:
            if name == "approved":
                continue
            d = parse_claim_response(sample_response(name))["decision"]
            o = engine.generate(d, config=self.proposed, offline_only=True, record_metrics=False)
            if not (o["guardrail"]["pass"] and d["status_title"].upper() in o["letter"]["body"].upper()):
                canary_fail.append(name)
        checks.append({"name": "canary on the remaining decision classes", "pass": not canary_fail,
                       "detail": "denied, pended, partial" if not canary_fail else f"failed: {canary_fail}"})
        ok = all(c["pass"] for c in checks)
        self.deploy = {"pass": ok, "checks": checks}
        if not ok:
            self._event("deploy", False, "deploy checks failed; configuration stays staged")
            return {"ok": False, "state": self.state, "deploy": self.deploy}
        self._rev += 1
        rec = {"revision": self._rev, "version": self.proposed["version"], "action": "promoted",
               "at": _now(), "config": copy.deepcopy(self.proposed)}
        self.history.append(rec)
        self.state = "production"
        self._event("deploy", True, f"revision {self._rev} (v{self.proposed['version']}) promoted to production")
        return {"ok": True, "state": self.state, "deploy": self.deploy, "revision": self._rev,
                "version": self.proposed["version"], "production": self._public(rec)}

    def rollback(self) -> dict:
        if len(self.history) < 2:
            return {"ok": False, "state": self.state, "error": "no earlier production revision to roll back to"}
        popped = self.history.pop()
        active = self.history[-1]
        self.state = "production"
        self._event("rollback", True,
                    f"rolled back from revision {popped['revision']} (v{popped['version']}) to revision "
                    f"{active['revision']} (v{active['version']})")
        return {"ok": True, "state": self.state, "active": self._public(active),
                "rolled_back": {"revision": popped["revision"], "version": popped["version"]},
                "events": self.events[-1:]}

    def production_request(self, engine: SyncLetterEngine, decision: dict, visitor: str = "") -> dict:
        rec = self.active()
        if rec is None:
            return {"ok": False, "error": "no production agent deployed"}
        out = engine.generate(decision, config=rec["config"], visitor=visitor)
        out.update({"ok": True, "revision": rec["revision"], "version": rec["version"]})
        self._event("request", True, f"revision {rec['revision']} answered {decision['request_id']} via {out['path']}")
        return out

    def _public(self, rec: dict) -> dict:
        return {"revision": rec["revision"], "version": rec["version"], "at": rec["at"], "action": rec["action"]}

    def state_view(self) -> dict:
        active = self.active()
        return {
            "state": self.state,
            "proposed": copy.deepcopy(self.proposed),
            "validation": self.validation,
            "eval": self.eval_report,
            "deploy": self.deploy,
            "production": self._public(active) if active else None,
            "production_config": copy.deepcopy(active["config"]) if active else None,
            "history": [self._public(h) for h in self.history],
            "events": self.events[-12:],
        }
