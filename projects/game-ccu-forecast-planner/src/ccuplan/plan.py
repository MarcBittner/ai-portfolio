"""The scaling plan as Kubernetes and Terraform text, and the code gate it must pass before anyone can apply it."""
from ccuplan import data, sim


def schedule(forecast: list[float], headroom: float) -> list[dict]:
    """Hourly floor of game servers, started early enough to be ready when the hour needs them."""
    targets = sim.plan_targets(forecast, headroom)
    step = 60 // data.STEP_MIN
    return [{"hour": h, "nodes": max(targets[h * step:(h + 1) * step])} for h in range(24)]


def blocks(rows: list[dict]) -> list[tuple[int, int, int]]:
    out: list[tuple[int, int, int]] = []
    for r in rows:
        if out and out[-1][2] == r["nodes"]:
            out[-1] = (out[-1][0], r["hour"] + 1, r["nodes"])
        else:
            out.append((r["hour"], r["hour"] + 1, r["nodes"]))
    return out


def scaled_object(rows: list[dict]) -> str:
    lead = sim.BOOT_STEPS * data.STEP_MIN
    lines = ["apiVersion: keda.sh/v1alpha1", "kind: ScaledObject", "metadata: {name: game-server, namespace: game}", "spec:",
             "  scaleTargetRef: {name: game-server}",
             f"  minReplicaCount: {min(r['nodes'] for r in rows) * sim.SERVERS_PER_NODE}",
             f"  maxReplicaCount: {sim.MAX_NODES * sim.SERVERS_PER_NODE}",
             "  triggers:", "    # safety net if the forecast is wrong", "    - type: prometheus",
             "      metadata:", "        serverAddress: http://prometheus.monitoring:9090",
             "        query: sum(game_connected_players)", f"        threshold: \"{int(sim.PLAYERS_PER_SERVER * 0.87)}\"",
             f"    # forecast floor, {lead} minutes ahead of each block (UTC)"]
    for start, end, nodes in blocks(rows):
        s = (start * 60 - lead) % 1440
        e = (end * 60 - lead) % 1440
        lines += ["    - type: cron", "      metadata:", "        timezone: Etc/UTC",
                  f"        start: \"{s % 60} {s // 60} * * 5\"" if start else "        start: \"0 0 * * 5\"",
                  f"        end: \"{e % 60} {e // 60} * * 5\"" if end < 24 else "        end: \"59 23 * * 5\"",
                  f"        desiredReplicas: \"{nodes * sim.SERVERS_PER_NODE}\""]
    return "\n".join(lines) + "\n"


def terraform(cloud: str, rows: list[dict], spot_share: float) -> str:
    lo = min(r["nodes"] for r in rows)
    hi = max(r["nodes"] for r in rows)
    node = sim.CLOUDS[cloud]["node"]
    cap = int(hi * 1.25) + 1
    spot_max = int(cap * spot_share)
    pools = [("on_demand", False, lo, cap - spot_max)] + ([("spot", True, 0, spot_max)] if spot_max else [])
    out = []
    for name, spot, mn, mx in pools:
        if cloud == "aws":
            out.append(f'resource "aws_eks_node_group" "game_{name}" {{\n  cluster_name    = var.cluster\n'
                       f'  node_group_name = "game-{name.replace("_", "-")}"\n  node_role_arn   = var.node_role_arn\n  subnet_ids      = var.subnet_ids\n'
                       f'  instance_types  = ["{node}"]\n  capacity_type   = "{"SPOT" if spot else "ON_DEMAND"}"\n'
                       f'  scaling_config {{\n    min_size     = {mn}\n    max_size     = {mx}\n    desired_size = {mn}\n  }}\n'
                       f'  lifecycle {{ ignore_changes = [scaling_config[0].desired_size] }}\n}}\n')
        else:
            out.append(f'resource "google_container_node_pool" "game_{name}" {{\n  name    = "game-{name.replace("_", "-")}"\n'
                       f'  cluster = var.cluster\n  autoscaling {{\n    total_min_node_count = {mn}\n    total_max_node_count = {mx}\n  }}\n'
                       f'  node_config {{\n    machine_type = "{node}"\n    spot         = {str(spot).lower()}\n  }}\n}}\n')
    return "\n".join(out)


def gate(rows: list[dict], forecast: list[float], report: dict, budget_usd: int, spot_share: float) -> list[dict]:
    step = 60 // data.STEP_MIN
    uncovered = [r["hour"] for r in rows
                 if r["nodes"] * sim.SERVERS_PER_NODE * sim.PLAYERS_PER_SERVER < max(forecast[r["hour"] * step:(r["hour"] + 1) * step])
                 and r["nodes"] < sim.MAX_NODES]
    peak = max(r["nodes"] for r in rows)
    return [
        {"check": "capacity covers the forecast in every hour", "ok": not uncovered,
         "detail": "all 24 hours covered" if not uncovered else f"short in hours {uncovered}"},
        {"check": "peak fits the cluster node limit", "ok": peak < sim.MAX_NODES, "detail": f"{peak} of {sim.MAX_NODES} nodes"},
        {"check": "day cost within budget", "ok": report["cost_usd"] <= budget_usd,
         "detail": f"${report['cost_usd']:,} against a ${budget_usd:,} cap"},
        {"check": "spot share safe for live games (50% or less)", "ok": spot_share <= 0.5,
         "detail": f"{round(spot_share * 100)}% spot; a reclaimed node ends the games on it"},
    ]
