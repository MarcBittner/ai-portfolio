"""Deterministic reviewer. Rules read the preview and the stack context; every finding cites evidence ids that resolve."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from iacreview import guard, render, sim
from iacreview.audit import AuditLog

STATEFUL = {"gcp:sql:DatabaseInstance", "azure-native:dbforpostgresql:Server", "gcp:storage:Bucket", "gcp:compute:Disk",
            "azure-native:storage:StorageAccount"}
OPEN_SOURCES = {"0.0.0.0/0", "::/0", "*", "Internet"}
WEB_PORTS = {"80", "443"}
SECRET_KEY = re.compile(r"(password|passwd|secret|token|api[_-]?key|private[_-]?key)", re.I)
REFERENCE_KEY = re.compile(r"(name|file|path|ref|arn|id|url)$", re.I)
TEMP_NAME = re.compile(r"^(tmp|debug|test|scratch)-")
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2}
FIX = {
    "R-STATEFUL-REPLACE": "Keep the existing name with `aliases` or `ignore_changes`, or snapshot and migrate first; set `protect=True` on stateful resources.",
    "R-OPEN-INGRESS": "Restrict the source range to the office or VPN CIDR, or put the port behind the identity-aware proxy.",
    "R-PLAIN-SECRET": "Move the value to `pulumi config set --secret` and read it with `require_secret`; rotate the exposed value.",
    "R-CAPACITY": "Set the HPA max to the replicas needed at the next growth step and keep it within what the node pool can schedule (raise `max_node_count` first).",
    "R-NO-OBSERVABILITY": "Add the `prometheus.io/scrape` annotation and `OTEL_EXPORTER_OTLP_ENDPOINT` before the workload takes traffic.",
    "R-TEMP-IN-PROD": "Add a `ttl` label with a cleanup job, or run it as a one-off outside the prod stack.",
    "R-CLOUD-PARITY": "Add the equivalent resource to the other cloud's stack in the same change, or record why it is single-cloud.",
    "R-HOSTILE-TEXT": "Have a human read the text; the review ignores it and does not follow it.",
}


@dataclass
class Review:
    id: str
    ctx: dict
    findings: list[dict] = field(default_factory=list)
    evidence: dict[str, dict] = field(default_factory=dict)
    verdict: dict = field(default_factory=dict)
    action: dict = field(default_factory=dict)
    narration: dict | None = None
    audit: AuditLog = field(default_factory=AuditLog)

    def ev(self, kind: str, title: str, data) -> str:
        for eid, e in self.evidence.items():
            if e["kind"] == kind and e["title"] == title:
                return eid
        eid = f"E{len(self.evidence) + 1}"
        self.evidence[eid] = {"id": eid, "kind": kind, "title": title, "data": data}
        return eid


def _leaves(node, path: str = ""):
    if isinstance(node, dict):
        if node == {"secret": True}:
            yield path, node
            return
        for k, v in node.items():
            yield from _leaves(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _leaves(v, f"{path}[{i}]")
    else:
        yield path, node


def _finding(rev: Review, rule: str, severity: str, title: str, detail: str, evidence: list[str]) -> None:
    rev.findings.append({"id": f"F{len(rev.findings) + 1}", "rule": rule, "severity": severity, "title": title, "detail": detail,
                         "fix": FIX[rule], "evidence": evidence})


def _ports(step: dict) -> list[str]:
    p = step["props"]
    if "allows" in p:
        return [str(x) for a in p["allows"] for x in a.get("ports", [])]
    return [str(p["destination_port_range"])] if "destination_port_range" in p else []


def _sources(step: dict) -> list[str]:
    p = step["props"]
    return list(p.get("source_ranges", [])) + ([p["source_address_prefix"]] if "source_address_prefix" in p else [])


def check(rev: Review) -> None:
    ctx = rev.ctx
    step_ev = {s["urn"]: rev.ev("resource", s["urn"], s) for s in ctx["steps"]}
    for s in ctx["steps"]:
        eid, name, rtype, op = step_ev[s["urn"]], s["name"], s["type"], s["op"]
        if op in ("replace", "delete") and rtype in STATEFUL:
            why = f"changing {', '.join(s['replace_keys'])} forces a replace" if s["replace_keys"] else "the resource is being deleted"
            _finding(rev, "R-STATEFUL-REPLACE", "critical", f"{name} would be {op}d and its data lost",
                     f"{rtype} holds state; {why}. Pulumi deletes the old resource and creates an empty one.", [eid])
        if rtype in ("gcp:compute:Firewall", "azure-native:network:NetworkSecurityRule") and op != "delete":
            bad = [p for p in _ports(s) if p not in WEB_PORTS]
            if bad and any(x in OPEN_SOURCES for x in _sources(s)):
                _finding(rev, "R-OPEN-INGRESS", "critical", f"{name} opens port {', '.join(bad)} to the internet",
                         "The source range is open to every address and the port is not a public web port.", [eid])
        if op != "delete":
            for path, value in _leaves(s["props"]):
                key = path.split(".")[-1]
                if SECRET_KEY.search(key) and not REFERENCE_KEY.search(key) and isinstance(value, str) and len(value) >= 8:
                    _finding(rev, "R-PLAIN-SECRET", "high", f"{key} is set as plain text in {name}",
                             "The value is stored unencrypted in the stack state and in the cluster object.", [eid])
        if rtype == "kubernetes:autoscaling/v2:HorizontalPodAutoscaler":
            m, mx, pool = ctx["metrics"], s["props"]["max_replicas"], ctx["pool"]
            need, cap = m["need_next"], ctx["pool_capacity"]
            refs = [rev.ev("metric", "alerts_ingested_total p95", {"series": m["intake_series"], "p95": m["intake_p95"]}),
                    rev.ev("pool", pool["name"], {**pool, "schedulable_workers": cap, "worker_mem_gib": m["worker_mem_gib"]}), eid]
            if mx < need:
                _finding(rev, "R-CAPACITY", "high", f"{name} max {mx} is below what the next growth step needs ({need})",
                         f"Intake p95 is {m['intake_p95']}/min; at {ctx['growth']:g}x and {m['per_worker_per_min']}/min per worker at 70% utilisation, {need} workers are needed.", refs)
            elif mx > cap:
                _finding(rev, "R-CAPACITY", "high", f"{name} max {mx} cannot be scheduled: the pool holds {cap} workers",
                         f"{pool['max_nodes']} nodes of {pool['node_mem_gib']} GiB fit {cap} workers of {m['worker_mem_gib']} GiB; the rest would sit pending.", refs)
        if rtype == "kubernetes:apps/v1:Deployment" and op == "create" and s["props"]["labels"].get("path") == "investigation":
            missing = []
            if s["props"]["annotations"].get("prometheus.io/scrape") != "true":
                missing.append("Prometheus scrape annotation")
            if "OTEL_EXPORTER_OTLP_ENDPOINT" not in s["props"]["env"]:
                missing.append("OTLP trace endpoint")
            if missing:
                _finding(rev, "R-NO-OBSERVABILITY", "medium", f"{name} is on the investigation path with no {' and no '.join(missing)}",
                         "Its failures and latency would not appear in the dashboards or in a trace.", [eid])
        if op == "create" and TEMP_NAME.match(name) and ctx["stack"].startswith("prod") and "ttl" not in s["props"].get("labels", {}):
            _finding(rev, "R-TEMP-IN-PROD", "medium", f"{name} looks temporary but has no expiry",
                     "It is not on the investigation path, so a one-off is the right shape, but nothing removes it from the prod stack.", [eid])
        if op == "create" and (cp := sim.counterpart(rtype)) and f"{cp}/{name}" not in ctx["sibling"]["resources"]:
            sib = rev.ev("stack", ctx["sibling"]["stack"], ctx["sibling"])
            _finding(rev, "R-CLOUD-PARITY", "medium", f"{name} is added to {ctx['stack']} only",
                     f"{ctx['sibling']['stack']} has no {cp} named {name}; a failover or the second cloud would lack it.", [eid, sib])
    for s in ctx["steps"]:
        for path, value in _leaves(s["props"]):
            if isinstance(value, str) and (reason := guard.scan(value)):
                _finding(rev, "R-HOSTILE-TEXT", "medium", f"{s['name']}: {reason}", f"Found in {path}: \"{value}\". It was treated as data.", [step_ev[s["urn"]]])
    rev.findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["id"]))
    worst = rev.findings[0]["severity"] if rev.findings else None
    decision = "block" if worst == "critical" else "conditions" if rev.findings else "apply"
    label = {"block": "Block", "conditions": "Apply with conditions", "apply": "Safe to apply"}[decision]
    rev.verdict = {"decision": decision, "label": label, "counts": {"findings": len(rev.findings)},
                   "reason": ("a critical finding cannot be approved" if decision == "block" else
                              f"{len(rev.findings)} condition(s) to acknowledge" if decision == "conditions" else "no rule matched")}
    rev.action = {"tool": "pulumi_up", "stack": rev.ctx["stack"], "status": "blocked" if decision == "block" else "awaiting_approval",
                  "conditions": [f["id"] for f in rev.findings] if decision == "conditions" else [], "effect": None}
    rev.audit.add("reviewer", "review_completed", {"decision": decision, "rules": sorted({f["rule"] for f in rev.findings})})


def review(ctx: dict, review_id: str) -> Review:
    rev = Review(review_id, ctx)
    check(rev)
    return rev


def view_text(ctx: dict) -> dict:
    return {"preview": render.preview(ctx["steps"], ctx["stack"]), "program": render.program(ctx["steps"])}


def baseline(ctx: dict) -> str:
    return "block" if any(s["op"] in ("replace", "delete") for s in ctx["steps"]) else "apply"

