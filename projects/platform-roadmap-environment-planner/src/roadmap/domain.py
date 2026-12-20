"""Facts for the planner: initiatives, scenarios and the capacity rules."""

from __future__ import annotations

ENVS = ["saas", "single_tenant", "govcloud"]
ENV_LABEL = {"saas": "multi-tenant SaaS", "single_tenant": "enterprise single-tenant", "govcloud": "government cloud"}
ONCALL_TAX = 0.15
RAMP = 0.5


def _i(iid, name, kind, effort, pull, toil, reliab, *, diff=False, buy=None, teams=3, deps=(), gov=None, gov_why="", st_window=False):
    return {"id": iid, "name": name, "kind": kind, "effort": effort, "pull": pull, "toil": toil, "reliab": reliab,
            "differentiator": diff, "buy_cost": buy, "teams": teams, "deps": list(deps),
            "gov_extra": gov, "gov_why": gov_why, "st_window": st_window}


INITIATIVES = [
    _i("service-template", "Golden-path service template with CI and observability baked in", "internal developer tooling", 1.0, 0, 40, 2),
    _i("tenant-config", "Tenant configuration service (one source of truth per environment)", "core service", 2.0, 4, 10, 2, diff=True, st_window=True),
    _i("feature-flags", "Feature-flag platform", "shared primitive", 1.5, 1, 15, 1, buy=0.5),
    _i("audit-events", "Shared audit-event pipeline", "shared primitive", 1.5, 4, 5, 2, diff=True, deps=["tenant-config"], gov=0.5, gov_why="the managed event bus is not offered in the government cloud; use the self-run broker", st_window=True),
    _i("llm-gateway", "Model gateway: routing, spend caps, logging for every AI feature", "shared primitive", 2.0, 6, 20, 2, diff=True, deps=["tenant-config"], gov=None, gov_why="no approved hosted model endpoint in the government cloud yet"),
    _i("deploy-pipeline", "One deploy pipeline for all three environments", "internal developer tooling", 2.5, 3, 60, 3, deps=["service-template"], gov=1.0, gov_why="promotion needs an air-gapped artifact mirror", st_window=True),
    _i("agent-sandbox", "Agentic engineering sandbox for the internal developer platform", "internal developer tooling", 1.5, 0, 25, 0, buy=0.6),
    _i("report-export", "Report export service (used by one product team)", "core service", 1.0, 2, 0, 0, teams=1),
    _i("data-model-lint", "Data-model standards linter and migration checks", "internal developer tooling", 0.75, 1, 12, 2, deps=["service-template"]),
]
BY_ID = {i["id"]: i for i in INITIATIVES}


def _s(sid, title, blurb, senior, new, govcloud, guided=False, oncall_load=1.0):
    return {"id": sid, "title": title, "blurb": blurb, "senior": senior, "new": new, "govcloud": govcloud,
            "guided": guided, "oncall_load": oncall_load}


SCENARIOS = [
    _s("steady-quarter", "A steady quarter, seven engineers", "No government-cloud commitment. What does the team build, buy or hand to product?", 7, 0, False, guided=True),
    _s("govcloud-commitment", "A government-cloud commitment lands", "Same team. Anything with no path into the government cloud must come off the roadmap, and the rest costs more.", 7, 0, True),
    _s("two-new-hires", "Two engineers still ramping", "Same roadmap, but two of the seven joined this quarter and count for half. Is the plan still honest?", 5, 2, False),
    _s("incident-quarter", "A rough on-call quarter", "Incident load doubles the on-call tax. The team has less to spend.", 7, 0, False, oncall_load=2.0),
]
SBY_ID = {s["id"]: s for s in SCENARIOS}


def capacity(s: dict) -> float:
    return round((s["senior"] + s["new"] * RAMP) * (1 - ONCALL_TAX * s["oncall_load"]), 2)
