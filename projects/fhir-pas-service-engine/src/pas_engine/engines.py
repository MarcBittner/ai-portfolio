"""The two service engines.

The asynchronous Triage engine queues bus events and a worker drains them in order.
The new synchronous letter-generation engine answers in the request: it redacts PHI, asks the
shared gateway for a small structured JSON narrative within a deadline, checks the reply with a
guardrail, and falls back to a deterministic notice from the decision facts if anything fails.
"""
from __future__ import annotations

import collections
import itertools
import json
import re
import time

from pas_engine import llm
from pas_engine.obs import Metrics, Trace
from pas_engine.pas import STATUS_TITLES

SYSTEM_PROMPT = (
    "You write the plain-language explanation in a prior-authorization decision notice. "
    'Reply with JSON only, with the shape {"summary": "one or two sentences", '
    '"next_steps": ["first step", "second step"]}. Give one to three short next steps. '
    "Use only the facts given. Do not invent identifiers, dates, codes or amounts. "
    "Never promise an outcome and never contradict the decision."
)
USER_TEMPLATE = "Decision: {status}. Service: {service}. Plan reason: {reason}. Write the summary and one to three next steps."

PATH_LABELS = {
    "model": "structured model answer (guardrail passed)",
    "template-deadline": "deterministic template (deadline reached)",
    "template-guardrail": "deterministic template (model reply rejected by the guardrail)",
    "template-unavailable": "deterministic template (no model answer available)",
}

FORBIDDEN = [
    (re.compile(r"\bguarantee(d|s)?\b", re.I), "promises a guarantee"),
    (re.compile(r"\bwill be (paid|covered|approved|reimbursed)\b", re.I), "promises a future outcome"),
    (re.compile(r"\d{5,}"), "contains a long number that could be an invented identifier"),
    (re.compile(r"\$\s?\d"), "contains an amount"),
]


def redact_for_model(decision: dict) -> dict:
    """Only the minimum the model needs: decision status, service description and plan reason."""
    return {
        "status": decision.get("status", ""),
        "service": (decision.get("service") or {}).get("display", ""),
        "reason": decision.get("reason") or "none given",
    }


def build_model_prompt(redacted: dict, template: str = USER_TEMPLATE) -> str:
    return template.format(**redacted)


def default_narrative(decision: dict) -> dict:
    status = decision.get("status")
    if status == "approved":
        return {
            "summary": "The plan has approved this request. The authorization reference and approved quantity "
                       "are shown with the decision details.",
            "next_steps": ["Keep the authorization reference with the scheduling record.",
                           "Tell the member the approval details."],
        }
    if status == "partial":
        return {
            "summary": "The plan has approved part of this request. The approved quantity is shown with the "
                       "decision details.",
            "next_steps": ["Schedule only the approved quantity.",
                           "Review the plan reason for the remainder."],
        }
    if status == "denied":
        return {
            "summary": "The plan has not approved this request. The plan's stated reason is shown with the "
                       "decision details.",
            "next_steps": ["Review the plan's reason with the ordering clinician.",
                           "If appropriate, ask the plan for a review or appeal."],
        }
    if status == "pended":
        return {
            "summary": "The plan has paused this request and asked for more information. The details it asked "
                       "for are shown with the decision.",
            "next_steps": ["Send the additional documentation the plan asked for.",
                           "Reply within the plan's response deadline."],
        }
    return {
        "summary": "A decision is recorded for this request.",
        "next_steps": ["Review the decision details with the care team."],
    }


def parse_narrative(text: str) -> tuple[dict | None, list[str]]:
    """Parse the model reply as JSON and check the shape before any guardrail runs."""
    problems: list[str] = []
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None, ["reply is not JSON"]
    try:
        obj = json.loads(raw[start:end + 1])
    except (ValueError, TypeError):
        return None, ["reply is not valid JSON"]
    if not isinstance(obj, dict):
        return None, ["JSON root is not an object"]
    summary = obj.get("summary")
    steps = obj.get("next_steps")
    if not isinstance(summary, str) or not summary.strip():
        problems.append("summary must be a non-empty string")
    elif len(summary) > 700:
        problems.append("summary is too long")
    if not isinstance(steps, list) or len(steps) > 3 or not all(isinstance(s, str) and s.strip() for s in steps):
        problems.append("next_steps must be a list of up to three strings")
    elif any(len(s) > 220 for s in steps):
        problems.append("a next step is too long")
    if problems:
        return None, problems
    return {"summary": summary.strip(), "next_steps": [s.strip() for s in steps]}, []


def check_narrative(narrative: dict, decision: dict) -> list[str]:
    """Guardrail on the parsed model reply: no promises, no invented identifiers, consistent with the decision."""
    text = " ".join([narrative["summary"], *narrative["next_steps"]])
    problems = [why for rx, why in FORBIDDEN if rx.search(text)]
    status = decision.get("status")
    if status in ("denied", "pended"):
        other = "pended" if status == "denied" else "denied"
        if re.search(rf"\b(is|was|has been|are|were|been)\s+(approved|authorized|certified|{other})\b", text, re.I):
            problems.append(f"contradicts the {status} decision (claims a different outcome)")
    if status == "approved" and re.search(
            r"\b(is|was|has been|are|were|been)\s+(denied|not approved|not certified|pended)\b", text, re.I):
        problems.append("contradicts the approved decision (claims denial)")
    return problems


def render_letter(decision: dict, narrative: dict) -> dict:
    """Deterministic notice: every identifier, code, date and amount comes from the decision facts."""
    status = decision.get("status", "")
    title = STATUS_TITLES.get(status, status.title())
    auth = decision.get("auth_reference") or "not issued"
    facts = [
        {"label": "Member", "value": f"{decision['patient']['name']} (member ID {decision['patient']['member_id']})"},
        {"label": "Request", "value": decision["request_id"]},
        {"label": "Plan", "value": decision.get("payer") or ""},
        {"label": "Provider", "value": decision.get("provider") or ""},
        {"label": "Service", "value": f"{decision['service']['display']} (code {decision['service']['code']}, "
                                      f"requested quantity {decision.get('requested_quantity', 0)})"},
        {"label": "Decision", "value": f"{title} ({decision.get('action_code')}: {decision.get('action')})"},
        {"label": "Approved quantity", "value": str(decision.get("approved_quantity", 0))},
        {"label": "Authorization reference", "value": auth},
        {"label": "Plan reason", "value": decision.get("reason") or ""},
    ]
    lines = [
        "PRIOR AUTHORIZATION DECISION NOTICE",
        "",
        f"Date: {(decision.get('decided_at') or '')[:10]}",
        f"To: {decision['patient']['name']}",
        f"Member ID: {decision['patient']['member_id']}",
        f"Request ID: {decision['request_id']}",
        f"Plan: {decision.get('payer') or ''}",
        f"Requested by: {decision.get('provider') or ''}",
        f"Service: {decision['service']['display']} (code {decision['service']['code']})",
        "",
        f"DECISION: {title.upper()}",
        f"Review action: {decision.get('action_code')} - {decision.get('action')}",
        f"Approved quantity: {decision.get('approved_quantity', 0)} of {decision.get('requested_quantity', 0)} requested",
        f"Authorization reference: {auth}",
    ]
    if decision.get("reason"):
        lines.append(f"Plan reason: {decision['reason']}")
    lines += ["", "What this means:", narrative["summary"], "", "Next steps:"]
    lines += [f"- {step}" for step in narrative["next_steps"]]
    if status in ("denied", "pended", "partial"):
        lines += ["", "If you disagree with this decision you may ask the plan for a review or appeal "
                      "within the plan's deadline."]
    lines += ["", "This is a synthetic demonstration notice and is not medical or benefits advice."]
    subject = f"Prior authorization decision for {decision['request_id']}: {title}"
    return {"subject": subject, "body": "\n".join(lines), "facts": facts, "status_title": title}


class SyncLetterEngine:
    """Synchronous service engine: an answer within the deadline, or a safe template."""

    def __init__(self, metrics: Metrics, deadline_ms: int = 12000, max_tokens: int = 160,
                 visitor: str = "") -> None:
        self.metrics = metrics
        self.deadline_ms = deadline_ms
        self.max_tokens = max_tokens
        self.visitor = visitor

    def generate(self, decision: dict, *, config: dict | None = None, deadline_ms: int | None = None,
                 simulate_slow_ms: int = 0, record_metrics: bool = True, offline_only: bool = False,
                 visitor: str = "") -> dict:
        cfg = config or {}
        deadline = int(deadline_ms if deadline_ms is not None
                       else (cfg.get("slo") or {}).get("deadline_ms", self.deadline_ms))
        max_tokens = int((cfg.get("model") or {}).get("max_tokens", self.max_tokens))
        system = (cfg.get("prompt") or {}).get("system") or SYSTEM_PROMPT
        template = (cfg.get("prompt") or {}).get("user_template") or USER_TEMPLATE
        t0 = time.perf_counter()
        trace = Trace()
        guardrail_rejected = False
        tier = "offline"
        llm_label = "deterministic template (offline path)"
        model_used = False
        problems: list[str] = []
        path = "template-unavailable"
        with trace.span("engine.sync.request", decision=decision.get("status"), deadline_ms=deadline):
            with trace.span("phi.redact"):
                redacted = redact_for_model(decision)
            narrative = default_narrative(decision)
            with trace.span("llm.generate", max_tokens=max_tokens) as sp:
                if offline_only:
                    sp["status"] = "skipped"
                    path = "template-unavailable"
                elif simulate_slow_ms > deadline:
                    sp["status"] = "deadline"
                    sp["attrs"]["simulated_model_ms"] = simulate_slow_ms
                    path = "template-deadline"
                    llm_label = (f"deterministic template (simulated model delay {simulate_slow_ms} ms "
                                 f"against a {deadline} ms deadline)")
                else:
                    remaining_ms = deadline - (time.perf_counter() - t0) * 1000
                    if remaining_ms <= 0:
                        sp["status"] = "deadline"
                        path = "template-deadline"
                        llm_label = f"deterministic template (deadline {deadline} ms reached before the model call)"
                    else:
                        timeout = max(0.2, min(45.0, remaining_ms / 1000))
                        res = llm.chat(system, build_model_prompt(redacted, template), fallback="",
                                       visitor=visitor or self.visitor, max_tokens=max_tokens, timeout=timeout)
                        tier = res.get("tier", "offline")
                        llm_label = res.get("label", "")
                        if res.get("text"):
                            parsed, parse_problems = parse_narrative(res["text"])
                            if parsed is None:
                                problems = parse_problems
                                guardrail_rejected = True
                                path = "template-guardrail"
                                sp["status"] = "rejected"
                            else:
                                problems = check_narrative(parsed, decision)
                                if problems:
                                    guardrail_rejected = True
                                    path = "template-guardrail"
                                    sp["status"] = "rejected"
                                else:
                                    if not parsed["next_steps"]:
                                        parsed["next_steps"] = default_narrative(decision)["next_steps"]
                                    narrative = parsed
                                    model_used = True
                                    path = "model"
                        elif "timeout" in llm_label:
                            path = "template-deadline"
                            sp["status"] = "deadline"
                        else:
                            path = "template-unavailable"
            with trace.span("guardrail.structured_output", path=path) as gs:
                if guardrail_rejected:
                    gs["status"] = "rejected"
                gs["attrs"]["problems"] = len(problems)
            with trace.span("letter.render"):
                letter = render_letter(decision, narrative)
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        if record_metrics:
            self.metrics.record(path=path, latency_ms=latency_ms, guardrail_rejected=guardrail_rejected,
                                status="ok", tier=tier)
        return {
            "letter": letter,
            "narrative": narrative,
            "path": path,
            "path_label": PATH_LABELS[path],
            "model_used": model_used,
            "llm": {"tier": tier, "label": llm_label, "used": model_used},
            "guardrail": {"pass": not guardrail_rejected, "problems": problems},
            "deadline_ms": deadline,
            "latency_ms": latency_ms,
            "redacted_for_model": redacted,
            "spans": trace.spans,
        }


def triage_action(decision: dict) -> str:
    return {
        "approved": "notify scheduling; attach authorization reference",
        "partial": "schedule the approved quantity; route the remainder to clinician review",
        "denied": "route to clinician review and appeal check",
        "pended": "request the missing documentation from the provider",
    }.get(decision.get("status"), "manual review")


class TriageEngine:
    """The existing asynchronous engine: events wait in a queue and a worker drains them in order."""

    def __init__(self) -> None:
        self.queue: collections.deque = collections.deque()
        self.processed: list[dict] = []
        self._seq = itertools.count(1)

    def reset(self) -> None:
        self.queue.clear()
        self.processed.clear()
        self._seq = itertools.count(1)

    def enqueue(self, decision: dict) -> dict:
        trace = Trace()
        with trace.span("engine.async.enqueue", topic="pas.decision"):
            msg = {"message_id": f"triage-{next(self._seq):04d}", "request_id": decision.get("request_id"),
                   "status": decision.get("status"), "payload": decision}
            self.queue.append(msg)
        return {"queued": True, "message_id": msg["message_id"], "queue_depth": len(self.queue),
                "mode": "async", "response": None, "spans": trace.spans}

    def drain(self) -> dict:
        trace = Trace()
        out = []
        with trace.span("engine.async.worker"):
            while self.queue:
                msg = self.queue.popleft()
                d = msg["payload"]
                urgent = d.get("urgency") == "urgent" or d.get("status") == "pended"
                result = {
                    "message_id": msg["message_id"],
                    "request_id": d.get("request_id"),
                    "status": d.get("status"),
                    "queue": "expedited-review" if urgent else "standard-review",
                    "turnaround_hours": 24 if urgent else 72,
                    "action": triage_action(d),
                }
                self.processed.append(result)
                out.append(result)
        return {"processed": out, "queue_depth": len(self.queue), "total_processed": len(self.processed),
                "mode": "async", "spans": trace.spans}
