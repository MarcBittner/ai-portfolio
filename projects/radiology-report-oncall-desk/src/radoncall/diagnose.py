"""A cause is named only when every one of its checks passes; otherwise the desk says it cannot tell."""
from radoncall.incidents import BASELINE_MS, HOPS, Incident

HYPOTHESES = {
    "capacity_lost": ("GPU capacity was lost", [
        ("GPU pods are waiting for a node", "gpu_pods_pending", lambda v: v >= 2),
        ("Fewer than 4 GPU nodes are ready", "gpu_nodes_ready", lambda v: v < 4),
        ("A node change preceded the page", "node_change", bool),
    ]),
    "bad_release": ("The new model release runs out of GPU memory", [
        ("The model was released just before", "model_release", bool),
        ("Pods are restarting out of memory", "oom_restarts", lambda v: v >= 3),
    ]),
    "interface_change": ("A sending site changed its HL7 feed", [
        ("More than 5% of messages fail to parse", "parse_error_rate", lambda v: v > 0.05),
        ("Errors come from a single site", "sites_with_errors", lambda v: v == 1),
        ("That site changed its interface", "interface_change", bool),
    ]),
    "downstream_slow": ("The receiving hospital system is slow", [
        ("Result acknowledgements are timing out", "ack_timeout_rate", lambda v: v > 0.10),
        ("The retry backlog is growing", "retry_backlog", lambda v: v > 100),
    ]),
}

ACTIONS = {
    "capacity_lost": ("Pause the node group upgrade and restore the previous AMI",
                      "aws eks update-nodegroup-version --cluster-name reports --nodegroup-name gpu --launch-template name=gpu,version=41",
                      "Do not roll back the model: it is healthy and only short of GPUs."),
    "bad_release": ("Roll back impression-model to the previous release",
                    "kubectl -n reports rollout undo deployment/impression-model",
                    "Do not add nodes: new pods would run out of memory too."),
    "interface_change": ("Hold site B messages in the dead-letter queue, add the new character set, then replay",
                         "hl7ctl route set --site B --to dead-letter --replayable",
                         "Do not drop the messages: every one is a report somebody is waiting for."),
    "downstream_slow": ("Open the circuit breaker for site D and buffer results for retry",
                        "hl7ctl breaker open --site D --buffer 6h",
                        "Do not roll back the model: impressions are being produced on time."),
    "unproven": ("Take no action; record it and watch", "", "No cause passed all of its checks, so nothing is changed."),
}


def trace(inc: Incident) -> list[dict]:
    return [{"hop": h, "ms": inc.spans[h], "baseline_ms": BASELINE_MS[h],
             "slow": inc.spans[h] > 3 * BASELINE_MS[h]} for h in HOPS]


def diagnose(inc: Incident) -> dict:
    tested = []
    for key, (name, checks) in HYPOTHESES.items():
        results = [{"check": label, "observed": inc.signals[sig], "passed": bool(rule(inc.signals[sig]))}
                   for label, sig, rule in checks]
        tested.append({"key": key, "name": name, "checks": results, "proven": all(r["passed"] for r in results)})
    proven = [t for t in tested if t["proven"]]
    cause = proven[0]["key"] if len(proven) == 1 else "unproven"
    title, command, not_this = ACTIONS[cause]
    return {
        "cause": cause,
        "cause_name": proven[0]["name"] if cause != "unproven" else "Cannot tell from this evidence",
        "hypotheses": tested,
        "trace": trace(inc),
        "events": [{"id": f"E{n}", "time": t, "text": x} for n, (t, x) in enumerate(inc.events, 1)],
        "action": {"title": title, "command": command, "not_this": not_this, "needs_approval": bool(command)},
    }


def approve(inc: Incident, approver: str) -> dict:
    action = diagnose(inc)["action"]
    if not action["needs_approval"]:
        return {"ran": False, "why": "There is no action to run for this page."}
    if not approver.strip():
        return {"ran": False, "why": "Refused: a named person has to approve."}
    return {"ran": True, "why": f"Approved by {approver.strip()[:60]}. Simulated: {action['command']}"}
