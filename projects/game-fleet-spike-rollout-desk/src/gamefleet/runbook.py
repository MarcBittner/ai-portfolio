"""Machine-readable runbook generated from a simulated run, so an agent or a human reads the same facts."""
from dataclasses import asdict

from gamefleet import sim


def build(scenario: str, pol: sim.Policy, res: dict) -> str:
    m = res["metrics"]
    lines = [
        "runbook: game-fleet-rollout",
        f"scenario: {scenario}",
        f"verified_by: simulator ({'pass' if res['pass'] else 'FAIL'})",
        "settings:",
        *[f"  {k}: {v}" for k, v in asdict(pol).items()],
        "expected:",
        f"  games_killed: {m['games_killed']}",
        f"  players_turned_away: {m['players_turned_away']}",
        f"  peak_pods: {m['peak_pods']}",
        f"  rollout_finished_min: {m['rollout_finished_min']}",
        "preconditions:",
        "  - pod startup time stays at or below 3 minutes",
        "  - database connections after surge stay under 80% of max_connections (pods x pool_size)",
        "abort_if:",
        "  - lobby wait over 1 minute for more than 1% of games",
        "  - any game killed by the rollout",
        "rollback: cordon new-version pods, uncordon old-version pods, wait for drain; never delete a pod with live games",
    ]
    if not res["pass"]:
        lines.insert(3, "failures: " + "; ".join(res["fails"]))
    return "\n".join(lines) + "\n"
