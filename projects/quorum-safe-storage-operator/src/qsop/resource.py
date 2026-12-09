"""The same state as a Kubernetes custom resource: spec is what was asked for, status is what is observed."""
from qsop.world import State, converged, has_quorum, healthy, voters


def conditions(s: State) -> list[dict]:
    ok = sum(healthy(s, m) for m in voters(s))
    unfenced = [n for n, v in s.sites if v != "up" and n not in s.fenced]
    return [
        {"type": "QuorumAvailable", "status": has_quorum(s), "reason": f"{ok} of {len(voters(s))} voters healthy"},
        {"type": "Reconciled", "status": converged(s), "reason": "matches spec" if converged(s) else "drift from spec"},
        {"type": "SitesReachable", "status": not unfenced, "reason": ", ".join(unfenced) or "all in use are up"},
    ]


def manifest(s: State) -> str:
    lines = ["apiVersion: storage.example.dev/v1alpha1", "kind: StorageCluster", "metadata:",
             "  name: orders-store", "spec:", "  replicas: 3", f'  version: "{s.target}"',
             "  placement: {dc-a: 2, cloud-b: 1}", "  upgradeStrategy: followers-first", "status:",
             f"  leader: {s.leader}", f"  ackedWrites: {s.acked}", "  members:"]
    lines += [f'    - {{name: {m.name}, cluster: {m.site}, role: {m.role}, healthy: {str(healthy(s, m)).lower()}, '
              f'index: {m.index}, version: "{m.version}"}}' for m in s.members]
    lines.append("  conditions:")
    lines += [f'    - {{type: {c["type"]}, status: "{c["status"]}", reason: "{c["reason"]}"}}' for c in conditions(s)]
    return "\n".join(lines)


def view(s: State) -> dict:
    return {"members": [{"name": m.name, "site": m.site, "role": m.role, "healthy": healthy(s, m),
                         "pod": m.pod, "disk": m.disk, "index": m.index, "behind": max(0, s.acked - m.index),
                         "version": m.version, "leader": has_quorum(s) and s.leader == m.name} for m in s.members],
            "sites": [{"name": n, "status": v, "fenced": n in s.fenced} for n, v in s.sites],
            "acked": s.acked, "quorum": has_quorum(s), "conditions": conditions(s), "manifest": manifest(s)}
