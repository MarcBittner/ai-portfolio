"""Prometheus text for the dashboard in deploy/grafana."""
from adoptdesk import plan
from adoptdesk.fleet import CHANGES, CLUSTERS


def render() -> str:
    out = ["# TYPE fleet_cluster_monthly_cost_usd gauge", "# TYPE fleet_cluster_drift_items gauge",
           "# TYPE fleet_change_clusters gauge"]
    for c in CLUSTERS:
        tags = f'cluster="{c["name"]}",cloud="{c["cloud"]}",team="{c["team"]}",tier="{c["tier"]}"'
        out.append(f"fleet_cluster_monthly_cost_usd{{{tags}}} {c['monthly_usd']}")
        out.append(f"fleet_cluster_drift_items{{{tags}}} {len(c['drift'])}")
    for change in CHANGES:
        p = plan.build(change)
        for state, n in (("scheduled", p["scheduled"]), ("held", len(p["held"]))):
            out.append(f'fleet_change_clusters{{change="{change}",state="{state}"}} {n}')
    return "\n".join(out) + "\n"
