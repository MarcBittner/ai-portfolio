from __future__ import annotations

import random

TOOLS = {
    "artifact-registry": {"name": "Artifact registry (Artifactory-style)", "sli": "successful pulls under 2 s", "target": 99.9, "owner": "Platform Core"},
    "code-quality": {"name": "Code-quality gate (SonarQube-style)", "sli": "scans finished inside 10 min", "target": 99.5, "owner": "Platform Core"},
    "source-control": {"name": "Source control (GitHub Enterprise-style)", "sli": "git operations and API calls succeeding", "target": 99.95, "owner": "Developer Experience"},
    "dev-portal": {"name": "Developer portal (Backstage-style)", "sli": "catalog and scaffolder requests succeeding", "target": 99.5, "owner": "Developer Experience"},
}

BUSINESS_UNITS = ["Rail Systems", "Smart Buildings", "Grid Software", "Imaging Devices", "Factory Software", "Mobility Cloud", "Corporate IT", "Data Platforms"]

WINDOW_MIN = 30 * 24 * 60
SEED = 20261230


def _teams() -> list[dict]:
    r = random.Random(SEED)
    out = []
    for i in range(48):
        bu = BUSINESS_UNITS[i % len(BUSINESS_UNITS)]
        paved = r.random() < (0.35 + 0.08 * (i % 5))
        out.append(
            {
                "team": f"{bu.split()[0].lower()}-team-{i // len(BUSINESS_UNITS) + 1}",
                "bu": bu,
                "repos": r.randint(8, 140),
                "in_portal": r.random() < 0.7,
                "scans_gated": r.random() < 0.55,
                "registry": r.choice(["central", "central", "central", "own-instance", "own-instance", "none"]),
                "paved_road": paved,
                "ci": r.choice(["golden-pipeline", "golden-pipeline", "custom-scripts", "legacy-jenkins"]),
            }
        )
    return out


TEAMS = _teams()


def _bad_minutes() -> dict[str, int]:
    return {"artifact-registry": 52, "code-quality": 118, "source-control": 9, "dev-portal": 190}


def slos() -> list[dict]:
    out = []
    for key, t in TOOLS.items():
        budget = round(WINDOW_MIN * (100 - t["target"]) / 100, 1)
        bad = _bad_minutes()[key]
        burn1h = {"artifact-registry": 14.8, "code-quality": 0.9, "source-control": 0.4, "dev-portal": 1.6}[key]
        burn6h = {"artifact-registry": 9.2, "code-quality": 1.1, "source-control": 0.5, "dev-portal": 1.4}[key]
        remaining = round(100 * (budget - bad) / budget, 1)
        page = burn1h >= 14.4 and burn6h >= 6
        ticket = not page and burn6h >= 1 and burn1h >= 1
        out.append(
            {
                "tool": key,
                **t,
                "budget_minutes": budget,
                "bad_minutes": bad,
                "budget_remaining_pct": remaining,
                "burn_1h": burn1h,
                "burn_6h": burn6h,
                "alert": "page" if page else "ticket" if ticket else "ok",
                "policy": "freeze risky changes, work the incident" if remaining < 0 else "slow rollouts, spend on reliability work" if remaining < 25 else "normal change velocity",
            }
        )
    return out


INCIDENTS = {
    "registry-storage-latency": {
        "title": "Artifact pulls slow after storage tier migration",
        "tool": "artifact-registry",
        "severity": "SEV2",
        "started": "09:12",
        "timeline": [
            ("09:12", "Burn-rate alert pages on-call: 1 h burn 14.8x, 6 h burn 9.2x (both over the page thresholds)."),
            ("09:15", "Incident commander assigned; severity SEV2 declared; comms lead opens the status channel."),
            ("09:22", "Dashboards: p99 pull latency 11 s, only for repositories on the new storage tier. Metadata calls normal."),
            ("09:31", "Change log: storage tier migration wave 3 finished 09:05. Correlated with the first slow pulls at 09:08."),
            ("09:38", "Mitigation: route the affected virtual repositories back to the previous tier. No data loss path."),
            ("09:47", "p99 back to 1.2 s. Alert clears. Incident moves to monitoring."),
        ],
        "blast": ["Mobility Cloud", "Factory Software", "Energy Grid"],
        "cause": "Cold cache on the new storage tier plus a per-repository lock that serialised large layer pulls.",
        "mitigation": "Reroute the virtual repositories to the previous tier; pause migration waves until a warm-up step exists.",
        "actions": [
            "Add a cache warm-up step and a pull-latency canary to the migration runbook (owner: Platform Core)",
            "Make migration waves gated on the registry error budget: no wave while remaining budget is under 25%",
            "Raise the page alert to include pipelines that block on pulls (owner: Developer Experience)",
        ],
    },
    "portal-catalog-outage": {
        "title": "Developer portal catalog returns 502 after plugin upgrade",
        "tool": "dev-portal",
        "severity": "SEV3",
        "started": "14:40",
        "timeline": [
            ("14:40", "Ticket alert: 6 h burn 1.4x. Synthetic catalog check failing from one of three regions."),
            ("14:48", "On-call finds a plugin upgrade deployed 14:31 with a changed database migration."),
            ("14:55", "Rollback of the plugin build."),
            ("15:02", "Synthetic checks green; scaffolder templates verified end to end."),
        ],
        "blast": ["Corporate IT", "Data Platforms"],
        "cause": "Plugin migration locked the catalog table longer than the readiness probe timeout.",
        "mitigation": "Roll back the plugin build; add the migration to the pre-production soak.",
        "actions": ["Run plugin upgrades in a canary instance with production-size data", "Add catalog read latency as a second SLI for the portal"],
    },
}


def estate() -> dict:
    n = len(TEAMS)
    pct = lambda f: round(100 * sum(1 for t in TEAMS if f(t)) / n)  # noqa: E731
    by_bu = []
    for bu in BUSINESS_UNITS:
        ts = [t for t in TEAMS if t["bu"] == bu]
        by_bu.append(
            {
                "bu": bu,
                "teams": len(ts),
                "paved_road_pct": round(100 * sum(t["paved_road"] for t in ts) / len(ts)),
                "central_registry_pct": round(100 * sum(t["registry"] == "central" for t in ts) / len(ts)),
                "scans_gated_pct": round(100 * sum(t["scans_gated"] for t in ts) / len(ts)),
                "legacy_ci": sum(t["ci"] == "legacy-jenkins" for t in ts),
            }
        )
    return {
        "teams": n,
        "repos": sum(t["repos"] for t in TEAMS),
        "paved_road_pct": pct(lambda t: t["paved_road"]),
        "central_registry_pct": pct(lambda t: t["registry"] == "central"),
        "own_registry_instances": sum(t["registry"] == "own-instance" for t in TEAMS),
        "in_portal_pct": pct(lambda t: t["in_portal"]),
        "scans_gated_pct": pct(lambda t: t["scans_gated"]),
        "legacy_ci_teams": sum(t["ci"] == "legacy-jenkins" for t in TEAMS),
        "by_bu": by_bu,
    }


def roadmap() -> list[dict]:
    e = estate()
    waves = []
    legacy = [t for t in TEAMS if t["ci"] == "legacy-jenkins"]
    own = [t for t in TEAMS if t["registry"] == "own-instance"]
    ungated = [t for t in TEAMS if not t["scans_gated"]]
    off_portal = [t for t in TEAMS if not t["in_portal"]]
    waves.append({"wave": 1, "theme": "Make the platform reliable enough to migrate onto", "teams": 0, "gate": "Every tool has an SLO, an on-call rota and a status page",
                  "work": [f"Publish SLOs for the 4 shared tools; registry is the first to breach its budget", "Adopt burn-rate paging and a common incident process (roles, severities, blameless review)"]})
    waves.append({"wave": 2, "theme": "Consolidate registries", "teams": len(own), "gate": "Registry budget above 25% remaining",
                  "work": [f"Move {len(own)} teams from their own registry instance to the central one ({e['central_registry_pct']}% on it today)", "Remote repositories and retention policies as code"]})
    waves.append({"wave": 3, "theme": "Golden pipeline and quality gates", "teams": len(legacy) + len(ungated),
                  "gate": "Code-quality scan SLO met two months running",
                  "work": [f"Retire legacy Jenkins for {len(legacy)} teams", f"Gate {len(ungated)} teams' merges on the quality scan ({e['scans_gated_pct']}% gated today)"]})
    waves.append({"wave": 4, "theme": "Portal as the front door", "teams": len(off_portal), "gate": "Portal catalog completeness above 95%",
                  "work": [f"Register {len(off_portal)} teams' services in the catalog ({e['in_portal_pct']}% today)", "Scaffolder templates produce repo, pipeline, SLO and on-call defaults together"]})
    return waves


SQUADS = [
    {"squad": "Registry and supply chain", "tool": "artifact-registry", "engineers": 4, "standard": "Signed artifacts, retention as code"},
    {"squad": "Quality and CI", "tool": "code-quality", "engineers": 3, "standard": "Golden pipeline, scan gates on merge"},
    {"squad": "Source control", "tool": "source-control", "engineers": 3, "standard": "Branch protection and policy as code"},
    {"squad": "Developer portal", "tool": "dev-portal", "engineers": 4, "standard": "Scaffolder templates, catalog completeness"},
]
FEATURE_SHARE = {"freeze risky changes, work the incident": 10, "slow rollouts, spend on reliability work": 40, "normal change velocity": 70}


def operating_model() -> dict:
    by_tool = {s["tool"]: s for s in slos()}
    rows = []
    for sq in SQUADS:
        slo = by_tool[sq["tool"]]
        feature = FEATURE_SHARE[slo["policy"]]
        rows.append(
            {
                **sq,
                "budget_remaining_pct": slo["budget_remaining_pct"],
                "alert": slo["alert"],
                "policy": slo["policy"],
                "feature_pct": feature,
                "reliability_pct": 100 - feature,
                "feature_engineers": round(sq["engineers"] * feature / 100, 1),
                "on_call": f"1 of {sq['engineers']} per week" if slo["alert"] != "ok" else "business hours, shared rota",
            }
        )
    total = sum(s["engineers"] for s in SQUADS)
    feature_total = round(sum(r["feature_engineers"] for r in rows), 1)
    return {
        "engineers": total,
        "feature_engineers": feature_total,
        "reliability_engineers": round(total - feature_total, 1),
        "rule": "Capacity follows the error budget: a squad whose budget is gone spends 90% on reliability, under 25% left 60%, otherwise 30%.",
        "squads": rows,
        "standards_adoption": [
            {"standard": "Golden pipeline", "pct": 100 - round(100 * sum(t["ci"] != "golden-pipeline" for t in TEAMS) / len(TEAMS))},
            {"standard": "Central registry", "pct": round(100 * sum(t["registry"] == "central" for t in TEAMS) / len(TEAMS))},
            {"standard": "Scan gate on merge", "pct": round(100 * sum(t["scans_gated"] for t in TEAMS) / len(TEAMS))},
            {"standard": "Catalog entry", "pct": round(100 * sum(t["in_portal"] for t in TEAMS) / len(TEAMS))},
        ],
    }
