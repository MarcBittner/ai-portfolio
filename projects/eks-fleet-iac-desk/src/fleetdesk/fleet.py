from __future__ import annotations

MIN_CILIUM = (1, 15)


def _ver(v: str) -> tuple[int, int]:
    parts = v.lstrip("v").split(".")
    return int(parts[0]), int(parts[1])


def check_fleet(fleet: dict) -> list[dict]:
    out: list[dict] = []

    def add(cluster: str, sev: str, area: str, msg: str) -> None:
        out.append({"cluster": cluster, "severity": sev, "area": area, "message": msg})

    for c in fleet.get("clusters", []):
        name = c["name"]
        prod = c.get("env") == "prod"
        for pool in c.get("nodepools", []):
            pn = pool["name"]
            if not pool.get("limits_cpu"):
                add(name, "high", "karpenter", f"NodePool {pn} has no CPU limit: a runaway deployment can scale it without bound")
            if prod and pool.get("capacity") == ["spot"] and not pool.get("stateful_ok", False) and pool.get("runs_stateful"):
                add(name, "high", "karpenter", f"NodePool {pn} is spot-only but hosts stateful pods; an interruption takes data nodes down")
            if prod and not pool.get("disruption_budget"):
                add(name, "medium", "karpenter", f"NodePool {pn} has no disruption budget; consolidation can drain many nodes at once")
            if len(pool.get("instance_families", [])) < 3 and pool.get("capacity") != ["on-demand"]:
                add(name, "medium", "karpenter", f"NodePool {pn} allows fewer than 3 instance families: spot capacity errors become likely")
        cil = c.get("cilium", {})
        if cil.get("version") and _ver(cil["version"]) < MIN_CILIUM:
            add(name, "medium", "cilium", f"Cilium {cil['version']} is older than the fleet baseline {MIN_CILIUM[0]}.{MIN_CILIUM[1]}")
        if prod and not cil.get("default_deny"):
            add(name, "high", "cilium", "No default-deny CiliumClusterwideNetworkPolicy: every pod can reach every pod")
        if not cil.get("hubble"):
            add(name, "low", "cilium", "Hubble flow logs are off, so denied traffic cannot be explained during an incident")
        for app in c.get("argocd_apps", []):
            an = app["name"]
            if app.get("sync") == "OutOfSync" and app.get("auto_sync"):
                add(name, "high", "argocd", f"{an} is OutOfSync with auto-sync on: syncs are failing, not pending")
            elif app.get("sync") == "OutOfSync":
                add(name, "medium", "argocd", f"{an} has drifted from git and nobody has synced it")
            if prod and app.get("auto_sync") and not app.get("prune_protected", True):
                add(name, "medium", "argocd", f"{an} auto-prunes in prod with no protection for stateful resources")
            if app.get("target_revision") in ("HEAD", "main", "master") and prod:
                add(name, "high", "argocd", f"{an} tracks a moving branch in prod; pin a tag or commit")
    out.sort(key=lambda f: ({"high": 0, "medium": 1, "low": 2}[f["severity"]], f["cluster"]))
    return out
