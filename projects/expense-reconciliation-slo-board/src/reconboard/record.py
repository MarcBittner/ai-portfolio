"""Hash-chained audit log, blameless postmortem and the control evidence built from them."""

from __future__ import annotations

import hashlib
import json
import re
import time

from . import llm, slo
from .sim import NOW, Scenario, clock

# Illustrative mapping for the demo, not an auditor's opinion.
CONTROLS = (
    ("SOC 2 CC7.2", "Anomalies are monitored", "alert"),
    ("SOC 2 CC7.4", "Incidents are responded to", "investigation"),
    ("SOC 2 CC8.1", "Changes are authorized", "approval"),
    ("PCI DSS 6.5.1", "Production changes are approved and reversible", "approval"),
    ("PCI DSS 10.2", "Actions are logged", "alert"),
    ("PCI DSS 12.10", "Incident response plan is carried out", "action"),
)


class Chain:
    def __init__(self):
        self.entries: list[dict] = []

    def add(self, kind: str, actor: str, detail: str, at: float | None = None) -> dict:
        body = {"seq": len(self.entries) + 1, "at": round(at if at is not None else time.time(), 3),
                "kind": kind, "actor": actor, "detail": detail,
                "prev": self.entries[-1]["hash"] if self.entries else "genesis"}
        body["hash"] = _digest(body)
        self.entries.append(body)
        return body

    def verify(self) -> bool:
        prev = "genesis"
        for e in self.entries:
            if e["prev"] != prev or e["hash"] != _digest({k: v for k, v in e.items() if k != "hash"}):
                return False
            prev = e["hash"]
        return True


def _digest(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def controls(chain: Chain) -> list[dict]:
    out = []
    for ref, title, kind in CONTROLS:
        hits = [e["seq"] for e in chain.entries if e["kind"] == kind]
        out.append({"control": ref, "title": title, "entries": hits, "status": "evidence attached" if hits else "no evidence yet"})
    return out


def facts(sc: Scenario, cause: str, action: str) -> dict:
    state = slo.evaluate(sc.series[sc.service], slo.SLOS[sc.service], NOW)
    return {"service": sc.service, "started": clock(sc.onset), "paged": clock(NOW), "minutes_before_page": NOW - sc.onset,
            "failed_requests": sc.failed_total, "budget_left_pct": state["budget_left_pct"],
            "cause": cause.replace("_", " "), "action": action}


def unsupported_numbers(text: str, source: dict) -> list[str]:
    allowed = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(source)))
    return [n for n in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")) if n not in allowed]


FOLLOW_UPS = {
    "matcher stalled": ["Alert on Pub/Sub oldest unacked message age", "Add a liveness probe that fails when the matcher stops acking"],
    "bad release": ["Add an automated canary analysis step that aborts on burn rate", "Add the failing 3DS response shape to contract tests"],
    "processor degraded": ["Automate processor failover behind the same burn-rate alert", "Add a per-processor SLI and timeout budget"],
    "capacity": ["Autoscale on pool saturation and load-test to 3x peak", "Require idempotency keys on every spend check"],
    "transient": ["No action; keep the short window that stopped this from paging"],
    "unknown": ["Add Cloud Trace spans on the matching path", "Run a game day for amount mismatches"],
}


SUMMARY_SYSTEM = "Write a two-sentence blameless incident summary. Use only the facts given. No names of people. No new numbers."


def postmortem(sc: Scenario, cause: str, action: str, chain: Chain, visitor: str = "") -> dict:
    f = facts(sc, cause, action)
    summary = (f"{f['service']} failed {f['failed_requests']} requests starting {f['started']}. "
               f"Cause: {f['cause']}. Response: {action}.")
    source, label = "written by code", None
    try:
        answer = llm.chat(SUMMARY_SYSTEM,
                          json.dumps(f), visitor, max_tokens=90, timeout=45)
        bad = unsupported_numbers(answer.text, f)
        if bad:
            source = f"model draft rejected (numbers not in the facts: {', '.join(bad[:3])}); written by code"
        else:
            summary, source, label = answer.text.strip(), "written by the model, numbers checked by code", answer.label
    except llm.LLMUnavailable as exc:
        source = f"written by code (no model answered: {exc})"
    lines = [f"# Blameless postmortem: {sc.title}", "", "## Summary", summary, "", "## Impact",
             f"- {f['failed_requests']} failed requests on {f['service']}",
             f"- Error budget left for the 30-day window: {f['budget_left_pct']}%", "", "## Timeline",
             *[f"- {e.text}" for e in sorted(sc.evidence, key=lambda e: e.minute)],
             f"- {clock(NOW)} burn-rate alert evaluated"]
    lines += [f"- audit #{e['seq']} {e['kind']} by {e['actor']}: {e['detail']}" for e in chain.entries]
    lines += ["", "## Follow-ups", *[f"- [ ] {item}" for item in FOLLOW_UPS[f["cause"]]]]
    return {"markdown": "\n".join(lines) + "\n", "summary_source": source, "model": label}
