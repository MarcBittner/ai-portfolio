"""Rollback runbook, Istio traffic split and post-incident timeline, assembled from the scenario and the verdict."""

from __future__ import annotations

from .judge import HOLD, PROMOTE, ROLLBACK, first_detection, next_weight


def target_weight(scn: dict, res: dict) -> int:
    if res["verdict"] == PROMOTE:
        return next_weight(scn["weight"])
    return 0 if res["verdict"] == ROLLBACK else scn["weight"]


def virtualservice(scn: dict, res: dict) -> str:
    svc, ns, w = scn["service"], scn.get("namespace", "default"), target_weight(scn, res)
    return (f"apiVersion: networking.istio.io/v1\nkind: VirtualService\nmetadata:\n  name: {svc}\n  namespace: {ns}\n"
            f"spec:\n  hosts:\n  - {svc}.{ns}.svc.cluster.local\n  http:\n  - name: primary\n    route:\n"
            f"    - destination:\n        host: {svc}\n        subset: stable\n      weight: {100 - w}\n"
            f"    - destination:\n        host: {svc}\n        subset: canary\n      weight: {w}\n")


def runbook(scn: dict, res: dict) -> list[str]:
    ch, svc, w = scn["change"], scn["service"], scn["weight"]
    ns = scn.get("namespace", "default")
    mig = ch.get("migration")
    if res["verdict"] == PROMOTE:
        return [f"Shift the canary subset from {w}% to {next_weight(w)}% (VirtualService below, or: kubectl argo rollouts -n {ns} promote {svc})",
                f"Keep the stable subset on {ch['ref_from']} for one more window",
                "Re-run this judge on the next window before the next step"]
    if res["verdict"] == HOLD:
        return [f"Leave the canary subset at {w}%: kubectl argo rollouts -n {ns} pause {svc}",
                "Do not start another deploy until the cause is named",
                "Re-run this judge when the window has been extended or the cause is fixed"]
    steps = [f"Send all traffic to the stable subset (canary weight 0, VirtualService below): kubectl argo rollouts -n {ns} abort {svc}"]
    if ch["kind"] == "chart":
        steps.append(f"Return the release to chart {ch['ref_from']}: helm rollback {svc} -n {ns}")
    else:
        steps.append(f"Return to revision {ch['ref_from']}: kubectl argo rollouts -n {ns} undo {svc}")
    if mig and not mig.get("reversible", True):
        steps.append(f"Migration {mig['id']} is one-way: do NOT roll the schema back. Keep the data as written and ship a forward fix")
    elif mig:
        steps.append(f"Run the down migration for {mig['id']} after traffic is off the canary")
    steps += ["Freeze further deploys to this service until the review is done",
              "Page the service owner and attach this window as the incident evidence"]
    if res["hard_gate"]:
        steps += [f"Re-apply PeerAuthentication mode STRICT in namespace {ns} and confirm with: istioctl x describe pod <canary-pod> -n {ns}",
                  "Treat as a security incident: list the callers that connected in plaintext from istio_requests_total{connection_security_policy=\"none\"} and start the review"]
    return steps


def timeline(scn: dict, res: dict) -> list[dict]:
    ch = scn["change"]
    out = [{"minute": 0, "event": f"Canary subset started at {scn['weight']}% on {ch['ref_to']} (stable {ch['ref_from']})"}]
    det = first_detection(scn)
    if det and res["verdict"] == ROLLBACK:
        out.append({"minute": det, "event": f"Judge first reaches a rollback verdict using only the first {det} minutes"})
    out.append({"minute": res["minutes"], "event": f"Full window of {res['minutes']} minutes judged: {res['verdict']}"})
    return out
