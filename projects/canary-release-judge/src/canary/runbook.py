"""Rollback runbook and post-incident timeline, assembled from the scenario and the verdict."""

from __future__ import annotations

from .judge import HOLD, PROMOTE, ROLLBACK, first_detection, next_weight


def runbook(scn: dict, res: dict) -> list[str]:
    ch, svc, w = scn["change"], scn["service"], scn["weight"]
    mig = ch.get("migration")
    if res["verdict"] == PROMOTE:
        return [f"Raise the canary weight from {w}% to {next_weight(w)}%: kubectl argo rollouts set weight {svc} {next_weight(w)}",
                f"Keep the previous revision ({ch['ref_from']}) ready for one more window",
                "Re-run this judge on the next window before the next step"]
    if res["verdict"] == HOLD:
        return [f"Leave the weight at {w}%: kubectl argo rollouts pause {svc}",
                "Do not start another deploy until the cause is named",
                "Re-run this judge when the window has been extended or the cause is fixed"]
    steps = [f"Stop the rollout and send all traffic to the baseline: kubectl argo rollouts abort {svc}"]
    if ch["kind"] == "prompt":
        steps.append(f"Revert the prompt config to {ch['ref_from']} in the config repo and let the pipeline sync it")
    else:
        steps.append(f"Return to revision {ch['ref_from']}: kubectl argo rollouts undo {svc} --to-revision={ch['ref_from']}")
    if mig and not mig.get("reversible", True):
        steps.append(f"Migration {mig['id']} is one-way: do NOT roll the schema back. Keep the data as written and ship a forward fix")
    elif mig:
        steps.append(f"Run the down migration for {mig['id']} after traffic is off the canary")
    steps += ["Freeze further deploys to this service until the review is done",
              "Page the service owner and attach this window as the incident evidence"]
    if res["hard_gate"]:
        steps.append("Treat as a data-handling incident: find which requests were affected from the audit log and start the privacy review")
    return steps


def timeline(scn: dict, res: dict) -> list[dict]:
    ch = scn["change"]
    out = [{"minute": 0, "event": f"Canary started at {scn['weight']}% on {ch['ref_to']} (baseline {ch['ref_from']})"}]
    det = first_detection(scn)
    if det and res["verdict"] == ROLLBACK:
        out.append({"minute": det, "event": f"Judge first reaches a rollback verdict using only the first {det} minutes"})
    out.append({"minute": res["minutes"], "event": f"Full window of {res['minutes']} minutes judged: {res['verdict']}"})
    return out
