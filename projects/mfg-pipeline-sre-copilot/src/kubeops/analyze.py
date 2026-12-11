"""Deterministic core: signals, change correlation, SLO burn, remediation proposals, postmortem.

The model never decides any of this; it only narrates what is computed here.
"""
import math
import re

from kubeops.redact import redact
from kubeops.scenarios import Incident, clock

SIGNALS = {
    "bad_config_change": [re.compile(r"OOMKilled|exit code 137"), re.compile(r"memory_working_set.*limit")],
    "capacity_iac_change": [re.compile(r"FailedScheduling|Insufficient cpu"), re.compile(r"max node group size|phase=\"Pending\"")],
    "network_policy_change": [re.compile(r"i/o timeout|connection timed out"), re.compile(r"db_connect_errors")],
    "image_regression": [re.compile(r"CrashLoopBackOff|Readiness probe failed"), re.compile(r"panic:")],
    "certificate_expiry": [re.compile(r"x509: certificate has expired"), re.compile(r"tls_handshake_errors|not renewed")],
}
CHANGE_MATCH = {
    "bad_config_change": re.compile(r"resources\.limits\.memory"),
    "capacity_iac_change": re.compile(r"node_pool\.max_size"),
    "network_policy_change": re.compile(r"NetworkPolicy"),
    "image_regression": re.compile(r"image \S+ -> "),
    "certificate_expiry": None,
}
LABEL = {
    "bad_config_change": "Resource-limit change in Git (Flux reconciled)",
    "capacity_iac_change": "Node-pool capacity cut in Terraform",
    "network_policy_change": "NetworkPolicy removed an egress path",
    "image_regression": "Bad image rollout",
    "certificate_expiry": "Expired TLS certificate (no change involved)",
    "undetermined": "Undetermined: evidence does not support a cause",
}
CORRELATION_WINDOW_MIN = 60
PAGE_FAST, PAGE_SLOW = 14.4, 6.0


def prepare(inc: Incident) -> tuple[list[dict], dict[str, int]]:
    out, total = [], {}
    for it in inc.items:
        text, counts = redact(it.text)
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        out.append({"id": it.id, "kind": it.kind, "t": it.t, "clock": clock(it.t), "text": text,
                    "service": it.service, "cluster": it.cluster})
    return out, total


def slo(inc: Incident) -> dict:
    budget = 1 - inc.slo_target
    burn = {w: round(r / budget, 1) for w, r in inc.err.items()}
    if (burn["1h"] >= PAGE_FAST and burn["5m"] >= PAGE_FAST) or (burn["6h"] >= PAGE_SLOW and burn["30m"] >= PAGE_SLOW):
        severity = "page"
    elif burn["1h"] >= 3 and burn["5m"] >= 3:
        severity = "ticket"
    else:
        severity = "none"
    consumed = math.fsum([burn["5m"] * inc.duration_min / (30 * 24 * 60) * 100])
    return {"target": inc.slo_target, "burn": burn, "severity": severity,
            "budget_consumed_pct": round(consumed, 2),
            "rule": "page if burn >= 14.4 on 1h and 5m, or >= 6 on 6h and 30m; ticket if >= 3 on 1h and 5m"}


def classify(items: list[dict]) -> tuple[str, dict[str, list[str]]]:
    hits: dict[str, list[str]] = {}
    for it in items:
        if it["kind"] == "change":
            continue
        for cause, rxs in SIGNALS.items():
            if any(rx.search(it["text"]) for rx in rxs):
                hits.setdefault(cause, []).append(it["id"])
    if not hits:
        return "undetermined", {}
    ranked = sorted(hits.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    if len(ranked) > 1 and len(ranked[0][1]) == len(ranked[1][1]):
        return "undetermined", hits
    return ranked[0][0], hits


def correlate(items: list[dict], cause: str, service: str, cluster: str) -> dict:
    rx = CHANGE_MATCH.get(cause)
    cands = []
    for it in items:
        if it["kind"] != "change":
            continue
        in_window = -CORRELATION_WINDOW_MIN <= it["t"] <= 0
        same_scope = it["cluster"] == cluster
        kind_ok = bool(rx and rx.search(it["text"]))
        cands.append({"id": it["id"], "t": it["t"], "in_window": in_window, "same_scope": same_scope,
                      "kind_match": kind_ok, "implicated": in_window and same_scope and kind_ok})
    imp = sorted((c for c in cands if c["implicated"]), key=lambda c: -c["t"])
    return {"culprit": imp[0]["id"] if imp else None, "candidates": cands}


NEEDS_SECOND_APPROVER = re.compile(r"^terraform apply")
SHA = re.compile(r"\b([0-9a-f]{7})\b")


def proposals(cause: str, inc: Incident, culprit_text: str = "") -> list[dict]:
    m = SHA.search(culprit_text)
    sha = m.group(1) if m else "HEAD"
    n, s, c = inc.namespace, inc.service, inc.cluster
    table = {
        "bad_config_change": [
            (f"git revert {sha} --no-edit", "Revert the limit change in Git (source of truth)"),
            (f"flux reconcile kustomization {s}-{c} --with-source", "Let Flux reconcile the revert"),
            (f"kubectl -n {n} rollout status deploy/{s}", "Watch the rollout finish"),
        ],
        "capacity_iac_change": [
            (f"terraform plan -var node_pool.max_size=previous -target=module.nodes_{c.replace('-', '_')}", "Preview restoring the node-pool ceiling"),
            (f"terraform apply -var node_pool.max_size=previous -target=module.nodes_{c.replace('-', '_')}", "Apply it (needs a second approver)"),
            ("kubectl get pods -A --field-selector=status.phase=Pending", "Confirm the Pending pods drain"),
        ],
        "network_policy_change": [
            (f"git revert {sha} --no-edit", "Restore the egress allow rule in Git"),
            (f"flux reconcile kustomization policies-{c} --with-source", "Reconcile the policy app"),
            (f"kubectl -n {n} describe networkpolicy default-deny-egress", "Verify the live policy"),
        ],
        "image_regression": [
            (f"kubectl -n {n} rollout undo deploy/{s}", "Roll back to the previous image"),
            (f"kubectl -n {n} rollout status deploy/{s}", "Watch the rollback"),
            (f"git revert {sha} --no-edit", "Revert the image bump in Git so Flux does not re-apply it"),
        ],
        "certificate_expiry": [
            (f"kubectl -n {n} describe certificate {s}-tls", "Inspect the Certificate and its last order"),
            (f"kubectl -n {n} get secret {s}-tls", "Check the secret's notAfter"),
        ],
        "undetermined": [
            (f"kubectl -n {n} get events --sort-by=.lastTimestamp", "Collect more evidence; no action justified yet"),
        ],
    }[cause]
    return [{"command": cmd, "why": why, "source": "runbook",
             "second_approver": bool(NEEDS_SECOND_APPROVER.match(cmd))} for cmd, why in table]


def timeline(items: list[dict], culprit: str | None, alert_clock: str) -> list[dict]:
    rows = [{"clock": it["clock"], "id": it["id"], "text": it["text"]} for it in items
            if it["kind"] != "change" or it["id"] == culprit]
    rows.append({"clock": alert_clock, "id": "alert", "text": "SLO burn-rate alert fires"})
    return sorted(rows, key=lambda r: r["clock"])


def postmortem(inc: Incident, cause: str, culprit: str | None, burn: dict, items: list[dict]) -> str:
    by = {i["id"]: i for i in items}
    if cause == "undetermined":
        return (f"# Review: {inc.title}\n\nNo postmortem. Burn rates ({burn['burn']['1h']}x on 1h) stay under the "
                f"paging rule and no evidence supports a cause. Action: keep the alert as a ticket and add the "
                f"missing signal that would have explained the blip.\n")
    lines = [f"# Postmortem draft: {inc.title}", "",
             f"**Impact:** {burn['budget_consumed_pct']}% of the 30-day error budget over {inc.duration_min} min "
             f"(burn {burn['burn']['5m']}x at peak). Severity by rule: {burn['severity']}.",
             f"**Cause:** {LABEL[cause]}."]
    if culprit:
        lines.append(f"**Trigger:** {by[culprit]['text']} ({by[culprit]['clock']}, [{culprit}]).")
    else:
        lines.append("**Trigger:** no deploy or infrastructure change in the window; the cause is time-based.")
    prevention = {
        "bad_config_change": "Add a pre-merge check that fails a memory limit below observed p95 working set.",
        "capacity_iac_change": "Require a plan review when node_pool.max_size drops below current usage; add a Pending-pods alert.",
        "network_policy_change": "Run a policy simulation against live egress flows in CI before applying default-deny.",
        "image_regression": "Gate rollouts on a canary readiness check with automatic rollback.",
        "certificate_expiry": "Alert at 21 and 7 days before notAfter; page on a failed renewal order.",
    }[cause]
    lines += ["", f"**Prevention:** {prevention}", "", "_Draft generated from computed evidence; the on-call owner edits and signs it._"]
    return "\n".join(lines)
