"""Game-server fleet on Kubernetes: three scaling strategies over one day, priced per 1,000 player-hours."""
import math

from ccuplan.data import STEP_MIN

PLAYERS_PER_SERVER = 100
SERVERS_PER_NODE = 8
BOOT_STEPS = 2  # 10 minutes: node join plus image pull
DOWN_STEPS = 6  # a node is released only after 30 minutes of surplus, so live games can finish
MAX_NODES = 120

# Illustrative on-demand and spot list prices per node-hour for a 16 vCPU compute node; edit for a real account.
CLOUDS = {"aws": {"name": "AWS EKS", "node": "c7i.4xlarge", "on_demand": 0.714, "spot": 0.29, "control_plane": 0.10},
          "gcp": {"name": "Google GKE", "node": "c2-standard-16", "on_demand": 0.835, "spot": 0.25, "control_plane": 0.10}}


def nodes_for(ccu: float, headroom: float) -> int:
    return max(2, math.ceil(ccu * (1 + headroom) / PLAYERS_PER_SERVER / SERVERS_PER_NODE))


def plan_targets(forecast: list[float], headroom: float) -> list[int]:
    """Predictive: nodes wanted now must cover the forecast peak across the boot window plus one step."""
    n = len(forecast)
    return [min(MAX_NODES, nodes_for(max(forecast[i:min(n, i + BOOT_STEPS + 2)]), headroom)) for i in range(n)]


def run(strategy: str, actual: list[float], forecast: list[float], cloud: str, headroom: float = 0.15,
        spot_share: float = 0.0, fixed_nodes: int | None = None) -> dict:
    price = CLOUDS[cloud]
    fixed = fixed_nodes or nodes_for(max(forecast), headroom)
    targets = plan_targets(forecast, headroom)
    ready = fixed if strategy == "fixed" else nodes_for(actual[0], headroom)
    booting: list[int] = []
    surplus = 0
    node_steps = lost = served = short_steps = 0.0
    trace = []
    for i, ccu in enumerate(actual):
        if booting:
            ready += booting.pop(0)
        if strategy == "fixed":
            want = fixed
        else:
            want = min(MAX_NODES, nodes_for(ccu, headroom))
            if strategy == "predictive":
                want = max(want, targets[i])
        have = ready + sum(booting)
        if want > have:
            while len(booting) < BOOT_STEPS:
                booting.append(0)
            booting[BOOT_STEPS - 1] += want - have
            surplus = 0
        elif want < ready:
            surplus += 1
            if surplus >= DOWN_STEPS:
                ready = want
                surplus = 0
        else:
            surplus = 0
        cap = ready * SERVERS_PER_NODE * PLAYERS_PER_SERVER
        served += min(ccu, cap)
        if ccu > cap:
            lost += (ccu - cap) * STEP_MIN
            short_steps += 1
        node_steps += ready + sum(booting)
        trace.append({"ccu": round(ccu), "capacity": cap})
    hours = STEP_MIN / 60
    rate = price["on_demand"] * (1 - spot_share) + price["spot"] * spot_share
    cost = node_steps * hours * rate + price["control_plane"] * len(actual) * hours
    player_hours = served * hours
    return {"strategy": strategy, "cloud": cloud, "cost_usd": round(cost), "node_hours": round(node_steps * hours),
            "cost_per_1k_player_hours": round(1000 * cost / player_hours, 3), "turned_away_player_min": round(lost),
            "minutes_short": int(short_steps * STEP_MIN), "trace": trace}


def compare(actual: list[float], forecast: list[float], headroom: float, spot_share: float) -> dict:
    return {c: {s: run(s, actual, forecast, c, headroom, spot_share) for s in ("fixed", "reactive", "predictive")}
            for c in CLOUDS}
