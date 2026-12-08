"""Diagnosis, patch generation and validation. Everything here is deterministic; the model only phrases the result (llm.py)."""

from __future__ import annotations

import re

import yaml

from . import chart

CAUSES = {
    "image_pull_unauthorized": "Image pull is refused",
    "storage_class_missing": "Storage class does not exist",
    "probe_port_mismatch": "Readiness probe checks the wrong port",
    "memory_limit_too_low": "Memory limit is below the workload's peak",
    "ingress_tls_missing": "Ingress certificate secret is missing",
    "ingress_class_missing": "Ingress class is not installed",
    "unschedulable_requests": "Resource requests fit no node",
    "egress_blocked": "Network policy blocks the auth service",
    "rbac_missing": "Service account has no Role",
    "cluster_incompatible": "Chart renders an API this cluster does not have",
    "values_key_typo": "Values key is not in the chart schema",
    "requests_exceed_limits": "Requests are larger than limits",
}

LOG_RULES = [
    ("image_pull_unauthorized", r"ImagePullBackOff|ErrImagePull|unauthorized: authentication required|pull access denied"),
    ("storage_class_missing", r"storageclass\.storage\.k8s\.io \"[^\"]*\" not found|ProvisioningFailed|persistentvolumeclaim .*pending"),
    ("probe_port_mismatch", r"Readiness probe failed: .*connection refused"),
    ("memory_limit_too_low", r"OOMKilled"),
    ("ingress_tls_missing", r"Error getting SSL certificate|ingress.*secret \"[^\"]+\" not found"),
    ("ingress_class_missing", r"ingress class .*(does not exist|not found)|no matching IngressClass"),
    ("unschedulable_requests", r"FailedScheduling.*Insufficient (cpu|memory)"),
    ("egress_blocked", r"dial tcp [0-9.]+:\d+: i/o timeout"),
    ("rbac_missing", r"forbidden: User \"system:serviceaccount:[^\"]+\" cannot"),
    ("cluster_incompatible", r"no matches for kind|requires Kubernetes"),
    ("values_key_typo", r"ephemeral disk|persistent storage not configured"),
]

NOTE_RULES = [
    (r"change freeze|freeze window", "risk", "high", "A change freeze limits when the patch can roll out."),
    (r"air.?gapped|no internet", "risk", "medium", "No internet from the nodes: images, charts and certificates have to come from inside."),
    (r"deadline|go-live|cutover", "risk", "high", "A fixed date is attached to this deployment."),
    (r"on-prem|bare.?metal|kubernetes 1\.\d+", "risk", "medium", "Older or self-run cluster: chart and API assumptions may not hold."),
    (r"no one else|nobody is on call|single engineer", "risk", "medium", "One person owns this on the customer side; there is no second pair of hands."),
    (r"rolled .* back|restarted every", "risk", "medium", "There was a previous failure or rollback; its logs may hold a second problem."),
    (r"private registry|pull secret", "requirement", "", "Images come from a private registry: a pull secret must exist in the namespace."),
    (r"two replicas|availability|\bHA\b", "requirement", "", "At least two replicas for availability."),
    (r"identity provider|SSO|OIDC|SAML", "requirement", "", "Sign-in through the customer's identity provider."),
    (r"audit", "requirement", "", "Audit events retained; configured outside this chart."),
    (r"autoscaling", "requirement", "", "Autoscaling for a known load peak."),
    (r"compliance", "requirement", "", "A compliance review sets the date."),
]

_SEV = {"confirmed": "high", "latent": "medium", "unconfirmed": "low"}


def symptoms(logs: list[str]) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for i, line in enumerate(logs, 1):
        for cause, pat in LOG_RULES:
            if re.search(pat, line, re.I):
                out.setdefault(cause, []).append(i)
    return out


def diagnose(c: dict) -> list[dict]:
    _, issues = chart.checks(c["values"], c["cluster"])
    hyp = symptoms(c["logs"])
    by_cause = {i["cause"]: i for i in issues}
    findings = []
    for cause in [*by_cause, *(k for k in hyp if k not in by_cause)]:
        issue = by_cause.get(cause)
        lines = [f"log:{n}  {c['logs'][n - 1][:160]}" for n in hyp.get(cause, [])]
        state = "confirmed" if issue and lines else "latent" if issue else "unconfirmed"
        ev = lines + (issue["evidence"] if issue else ["values and cluster state show no matching fault"])
        findings.append({"id": cause, "title": CAUSES.get(cause, cause), "state": state, "severity": _SEV[state], "detail": issue["detail"] if issue else
                         "The log reports it, but the recorded values and cluster state do not support it. Ask the customer for fresh `kubectl describe` output.",
                         "evidence": ev, "fix": issue["fix"] if issue else None, "owner": issue["owner"] if issue else "customer",
                         "escalate": issue["escalate"] if issue else ""})
    return findings


def validate(c: dict, text: str) -> dict:
    try:
        values = yaml.safe_load(text) or {}
        if not isinstance(values, dict):
            raise ValueError("values must be a mapping")
        rows, issues = chart.checks(values, c["cluster"])
    except (yaml.YAMLError, ValueError, TypeError, KeyError, AttributeError) as exc:
        return {"parse_ok": False, "error": f"values do not parse or hold a bad value: {exc}"[:300], "checks": [], "issues": [], "status": "blocked", "rollout": []}
    v = chart.merged(values)
    rollout = ([f"deployment/proxy: {v['replicas']}/{v['replicas']} pods ready, readiness on :{v['probes']['readinessPort']}",
                f"image pulled from {v['image']['repository'].split('/')[0]}"]
               + ([f"pvc/data-proxy bound ({v['persistence']['storageClass'] or 'default'}, {v['persistence']['size']})"] if v["persistence"]["enabled"] else [])
               + ([f"ingress {v['ingress']['host']} admitted with certificate {v['ingress']['tlsSecret']}"] if v["ingress"]["enabled"] else [])
               if not issues else [f"would fail: {i['detail']}" for i in issues])
    return {"parse_ok": True, "checks": rows, "issues": [{k: i[k] for k in ("cause", "detail", "owner")} for i in issues],
            "status": "ready" if not issues else "blocked", "rollout": rollout}


def generate(c: dict) -> dict:
    findings = diagnose(c)
    ops = [op for f in findings if f["fix"] for op in f["fix"]["ops"]]
    patched = chart.apply_ops(c["values"], ops)
    text = chart.dump(patched)
    val = validate(c, text)
    unconfirmed = [f for f in findings if f["state"] == "unconfirmed"]
    blockers = [f"{i['detail']} (waiting on {i['owner']})" for i in val["issues"]] + [f"unexplained symptom: {f['title']}" for f in unconfirmed]
    return {"diff": chart.diff(c["values"], patched), "values": text, "validation": val, "blockers": blockers,
            "status": "ready" if val["status"] == "ready" and not unconfirmed else "blocked",
            "escalations": [f["id"] for f in findings if f["escalate"] == "product"]}


def analyze(c: dict, findings: list[dict], gen: dict) -> dict:
    reqs, risks = [], []
    for n, line in enumerate(c["notes"].splitlines(), 1):
        for pat, kind, sev, text in NOTE_RULES:
            if re.search(pat, line, re.I):
                (reqs if kind == "requirement" else risks).append({"text": text, "severity": sev, "source": f"notes:{n}", "quote": line.strip()})
    dated = any("date" in r["text"] for r in risks) or any("freeze" in r["text"] for r in risks)
    for f in findings:
        if f["state"] == "unconfirmed":
            risks.append({"text": f"{f['title']}: logged but not supported by the recorded state.", "severity": "medium", "source": f["evidence"][0].split()[0].rstrip(":"), "quote": ""})
        if f["owner"] == "customer" and f["state"] != "unconfirmed":
            risks.append({"text": f"{f['title']}: only the customer can fix it" + ("; the go-live date is at risk." if dated else "."),
                          "severity": "high" if dated else "medium", "source": f["evidence"][0].split()[0].rstrip(":"), "quote": ""})
    plan = [{"step": f"Reproduce from the pasted values and logs: {len(findings)} fault(s) found" if findings else "Release is healthy: no fault found in values, logs or cluster state",
             "owner": "fde", "source": "diagnosis"}]
    for f in findings:
        if f["fix"]:
            plan.append({"step": f"Patch: {f['fix']['text']}", "owner": f["owner"], "source": f["id"]})
        elif f["state"] == "unconfirmed":
            plan.append({"step": f"Ask for fresh describe output about: {f['title'].lower()}", "owner": "customer", "source": f["id"]})
        else:
            plan.append({"step": f"Customer supplies what is missing: {f['title'].lower()}", "owner": "customer", "source": f["id"]})
        if f["escalate"] == "product":
            plan.append({"step": f"Write the product case: {f['title'].lower()}", "owner": "product", "source": f["id"]})
    plan.append({"step": "Validate the patched values against the recorded cluster state, then roll out" + (" outside the freeze" if "freeze" in c["notes"].lower() else ""),
                 "owner": "fde", "source": "validator"})
    return {"requirements": reqs, "risks": risks, "plan": plan, "validated": gen["status"] == "ready"}


def full(c: dict) -> dict:
    findings = diagnose(c)
    gen = generate(c)
    return {"customer": c["id"], "release": c["release"], "findings": findings, "generated": gen, "status": gen["status"], "analysis": analyze(c, findings, gen)}


def facts(c: dict, out: dict) -> dict:
    f = out["findings"]
    return {"customer": c["name"], "revision": c["release"]["revision"], "faults": len(f), "patched": sum(1 for x in f if x["fix"]),
            "customer_actions": sum(1 for x in f if not x["fix"]), "causes": [x["id"].replace("_", " ") for x in f], "status": out["status"],
            "kube": f"1.{c['cluster']['kube_minor']}", "product_cases": len(out["generated"]["escalations"])}
