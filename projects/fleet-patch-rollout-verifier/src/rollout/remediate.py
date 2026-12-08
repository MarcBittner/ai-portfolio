"""One proposed change per finding: a diff, a blast radius against the fleet, and a simulated effect."""

from rollout.fleet import FIXED_VERSION, Fleet

LIMIT_PCT = 12.0
CANARY = 2

DIFFS = {
    "UNREACHABLE_ACCOUNT": ("restore_repo_endpoint", "Restore the package-repository route in {value}",
                            '--- accounts/{value}/network.tf\n+++ accounts/{value}/network.tf\n'
                            ' resource "aws_vpc_endpoint" "pkg_repo" {{\n-  route_table_ids = []\n'
                            '+  route_table_ids = [aws_route_table.private.id]\n }}\n'),
    "RESTART_PENDING": ("rolling_restart", "Rolling restart of the {value} service",
                        "aws ssm send-command --document-name restart-service \\\n"
                        "  --targets Key=tag:group,Values={value} --max-concurrency 25% --max-errors 1\n"),
    "FIPS_DRIFT": ("reapply_fips_config", "Re-apply the FIPS crypto mode on tenant {value}",
                   "--- tenants/{value}/crypto.conf\n+++ tenants/{value}/crypto.conf\n"
                   "-fips_mode = off\n+fips_mode = on\n"),
    "STALE_EVIDENCE": ("restart_collector", "Restart the inventory collector in {value}",
                       "aws ssm send-command --document-name restart-collector \\\n"
                       "  --targets Key=tag:region,Values={value} --max-concurrency 50%\n"),
    "STALE_TEMPLATE": ("rebuild_golden_image", "Rebuild the {value} golden image and replace its hosts",
                       "--- images/{value}.pkr.hcl\n+++ images/{value}.pkr.hcl\n"
                       f'-  base_image = "golden-pre-fix"\n+  base_image = "golden-openssl-{FIXED_VERSION}"\n'),
}


def propose(f: dict, fleet: Fleet) -> dict:
    action, title, diff = DIFFS[f["cause"]]
    n = len(fleet.in_scope)
    pct = round(100 * f["count"] / n, 1)
    blocked = pct > LIMIT_PCT
    return {"id": f"p:{f['id']}", "finding": f["id"], "action": action, "title": title.format(value=f["value"]),
            "diff": diff.format(value=f["value"]), "scope": f["hosts"], "status": "proposed",
            "blast": {"hosts": f["count"], "pct": pct, "limit": LIMIT_PCT, "blocked": blocked,
                      "reason": f"{f['count']} of {n} hosts ({pct}%) exceeds the {LIMIT_PCT:g}% limit; "
                                "approve the canary first" if blocked else ""}}


def canary(p: dict, n: int) -> dict:
    scope = p["scope"][:CANARY]
    return {**p, "id": p["id"] + ":canary", "title": p["title"] + f" (canary: {len(scope)} hosts)",
            "scope": scope, "status": "proposed",
            "blast": {"hosts": len(scope), "pct": round(100 * len(scope) / n, 1), "limit": LIMIT_PCT,
                      "blocked": False, "reason": ""}}


def apply_effect(fleet: Fleet, p: dict) -> None:
    by_id = fleet.by_id()
    for hid in p["scope"]:
        h = by_id[hid]
        a = p["action"]
        if a == "restore_repo_endpoint":
            h.status, h.running = "installed", FIXED_VERSION
        elif a == "rolling_restart":
            h.restart_pending, h.running = False, FIXED_VERSION
        elif a == "reapply_fips_config":
            h.fips = True
        elif a == "restart_collector":
            h.age_h = 1
    if p["action"] == "rebuild_golden_image" and not p["id"].endswith(":canary"):
        fleet.stale_templates.discard(p["finding"].split(":", 1)[1])
