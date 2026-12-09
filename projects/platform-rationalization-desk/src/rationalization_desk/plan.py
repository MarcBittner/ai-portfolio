"""Retirement plan: code computes savings, migration cost and what blocks the plan."""

from rationalization_desk import catalog

PROPOSED = ["CRM-B", "MW-OLD", "WEB-B"]
CFO_ASK = ["CRM-B", "MW-OLD", "WEB-B", "ERP-1"]
MIGRATION_BUDGET_K = 800


def evaluate(retire: list[str]) -> dict:
    retire = [r for r in dict.fromkeys(retire) if r in catalog.BY_ID]
    groups = catalog.groups()
    blocked = []
    for r in retire:
        peers = [x for x in groups[catalog.BY_ID[r]["group"]] if x != r and x not in retire]
        if not peers:
            blocked.append({"id": r, "why": f"{r} is the only {catalog.BY_ID[r]['group']} "
                                            "platform left, so there is nowhere to move its users"})
    moved = [catalog.BY_ID[r] for r in retire]
    saving = sum(p["cost_k"] for p in moved)
    links = sum(p["links"] for p in moved)
    migration = links * catalog.MIGRATION_K_PER_LINK
    weeks = links * catalog.WEEKS_PER_LINK
    users = sum(p["users"] for p in moved)
    risky = sorted({r for r in retire if catalog.scorecard(catalog.BY_ID[r])["meets_targets"]})
    return {"retire": retire, "saving_k": saving, "migration_k": migration, "links": links,
            "weeks": weeks, "users_moved": users, "budget_k": MIGRATION_BUDGET_K,
            "within_budget": migration <= MIGRATION_BUDGET_K, "blocked": blocked,
            "year1_net_k": saving - migration, "retiring_healthy": risky,
            "ok": not blocked and migration <= MIGRATION_BUDGET_K}


def rules_note(ev: dict) -> str:
    if not ev["retire"]:
        return "No platform is selected for retirement."
    ids = ", ".join(ev["retire"])
    if ev["blocked"]:
        return (f"Retiring {ids} cannot go ahead: {ev['blocked'][0]['why']}. "
                f"On paper it saves {ev['saving_k']}k a year.")
    verdict = ("fits" if ev["within_budget"] else
               f"is over the {ev['budget_k']}k migration budget")
    return (f"Retire {ids}: saves {ev['saving_k']}k a year and moves {ev['users_moved']} users. "
            f"It means re-pointing {ev['links']} integrations, about {ev['migration_k']}k and "
            f"{ev['weeks']:g} engineer-weeks, which {verdict}. Year-one net is {ev['year1_net_k']}k.")
