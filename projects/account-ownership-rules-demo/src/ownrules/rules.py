"""Rules of engagement: who owns each account, which rule decided, and where two rules disagree."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

RULES = ("partner", "parent", "inactivity")
TITLES = {"partner": "Registered partner deal", "parent": "Parent owns subsidiaries",
          "inactivity": "Inactivity reassignment", "keep": "No rule applies"}


class Rules(BaseModel):
    order: list[Literal["partner", "parent", "inactivity"]] = list(RULES)
    parent_scope: Literal["off", "same_region", "global"] = "off"
    inactivity_days: int = Field(0, ge=0, le=720)
    protect_customers: bool = True
    protect_pipeline: int = Field(0, ge=0, le=100_000_000)
    partner_days: int = Field(0, ge=0, le=720)

    @field_validator("order")
    @classmethod
    def each_once(cls, v):
        if sorted(v) != sorted(RULES):
            raise ValueError("order must name partner, parent and inactivity once each")
        return v


def depth_first(accounts):
    """Parents before children, so a child sees its parent's final owner."""
    by_id = {a["id"]: a for a in accounts}

    def depth(a):
        n = 0
        while a["parent"]:
            a, n = by_id[a["parent"]], n + 1
        return n

    return sorted(accounts, key=lambda a: (depth(a), a["id"]))


def decide(accounts, reps, rules: Rules):
    by_id = {a["id"]: a for a in accounts}
    load = {r["name"]: 0 for r in reps}
    for a in accounts:
        if a["owner"] in load:
            load[a["owner"]] += a["pipeline"]
    owners, rows = {}, []

    for a in depth_first(accounts):
        claims, notes = {}, []
        if rules.partner_days and a["partner"]:
            if a["partner_deal_age"] <= rules.partner_days:
                why = (f"{a['partner']} registered a deal {a['partner_deal_age']} days ago "
                       f"(protected for {rules.partner_days}): the owner stays with the partner.")
                claims["partner"] = (a["owner"], why)
            else:
                notes.append(f"The registration by {a['partner']} expired ({a['partner_deal_age']} days old).")

        parent = by_id.get(a["parent"])
        if parent and rules.parent_scope != "off":
            if rules.parent_scope == "global" or parent["region"] == a["region"]:
                who = owners[parent["id"]]
                claims["parent"] = (who, f"{parent['name']} is the parent and {who or 'nobody'} owns it.")
            else:
                notes.append(f"Parent is in {parent['region']}; only same-region parents count.")

        if rules.inactivity_days and a["idle_days"] > rules.inactivity_days:
            if a["customer"] and rules.protect_customers:
                notes.append(f"Idle {a['idle_days']} days, but customers are protected.")
            elif rules.protect_pipeline and a["pipeline"] >= rules.protect_pipeline:
                notes.append(f"Idle {a['idle_days']} days, but open pipeline protects it.")
            else:
                pool = [r["name"] for r in reps if r["region"] == a["region"] and r["segment"] == a["segment"]
                        and r["name"] != a["owner"]]
                if pool:
                    who = min(pool, key=lambda n: (load[n], n))
                    why = (f"Idle {a['idle_days']} days (limit {rules.inactivity_days}): "
                           f"goes to {who}, the lightest {a['region']} {a['segment']} book.")
                    claims["inactivity"] = (who, why)
                else:
                    notes.append(f"Idle {a['idle_days']} days, but no other {a['region']} {a['segment']} rep exists.")

        winner = next((r for r in rules.order if r in claims), "keep")
        owner, reason = claims.get(winner, (a["owner"], "No rule moves it."))
        losers = [r for r in rules.order if r in claims and claims[r][0] != owner]
        if owner != a["owner"]:
            load[a["owner"]] = load.get(a["owner"], 0) - a["pipeline"]
            load[owner] = load.get(owner, 0) + a["pipeline"]
        owners[a["id"]] = owner
        rows.append({**a, "new_owner": owner, "rule": winner, "rule_title": TITLES[winner], "reason": reason,
                     "conflicts": [f"{TITLES[r]} wanted {claims[r][0]}." for r in losers],
                     "notes": notes, "moved": owner != a["owner"]})
    rows.sort(key=lambda r: r["id"])
    return rows


def split_families(rows):
    """Families (a top parent and everything under it) worked by more than one owner."""
    by_id = {r["id"]: r for r in rows}
    before, after = {}, {}
    for r in rows:
        top = r
        while top["parent"]:
            top = by_id[top["parent"]]
        before.setdefault(top["id"], set()).add(r["owner"])
        after.setdefault(top["id"], set()).add(r["new_owner"])
    return sum(len(s) > 1 for s in before.values()), sum(len(s) > 1 for s in after.values())


def summary(rows, reps):
    books = []
    names = [r["name"] for r in reps]
    names += sorted({r[k] for r in rows for k in ("owner", "new_owner")} - set(names) - {""})
    info = {r["name"]: r for r in reps}
    for n in names:
        books.append({
            "rep": n,
            "region": info.get(n, {}).get("region", ""),
            "segment": info.get(n, {}).get("segment", ""),
            "accounts_before": sum(r["owner"] == n for r in rows),
            "accounts_after": sum(r["new_owner"] == n for r in rows),
            "pipeline_before": sum(r["pipeline"] for r in rows if r["owner"] == n),
            "pipeline_after": sum(r["pipeline"] for r in rows if r["new_owner"] == n),
        })
    before, after = split_families(rows)
    return {
        "accounts": len(rows),
        "moved": sum(r["moved"] for r in rows),
        "pipeline_moved": sum(r["pipeline"] for r in rows if r["moved"]),
        "conflicts": sum(bool(r["conflicts"]) for r in rows),
        "split_families_before": before,
        "split_families_after": after,
        "books": books,
    }


def record(rules: Rules, rows, s) -> str:
    """An architecture decision record for the chosen rules, in Markdown."""
    scope = {"off": "a parent does not decide the owner of a subsidiary",
             "same_region": "a parent's owner also owns its subsidiaries in the same region",
             "global": "a parent's owner also owns its subsidiaries in every region"}[rules.parent_scope]
    idle = (f"an account idle more than {rules.inactivity_days} days is reassigned"
            if rules.inactivity_days else "inactivity never moves an account")
    partner = (f"a partner-registered deal keeps its owner for {rules.partner_days} days"
               if rules.partner_days else "partner registrations do not protect an owner")
    safe = ["customers"] if rules.protect_customers else []
    if rules.protect_pipeline:
        safe.append(f"accounts with ${rules.protect_pipeline:,} or more of open pipeline")
    lines = [
        "# Decision record: account ownership rules", "", "Status: proposed", "",
        "## Decision",
        f"- Order of precedence: {', then '.join(TITLES[r].lower() for r in rules.order)}.",
        f"- Hierarchy: {scope}.", f"- Inactivity: {idle}.", f"- Partners: {partner}.",
        f"- Never reassigned for inactivity: {' and '.join(safe) or 'nothing'}.", "",
        "## Effect on the accounts loaded",
        f"- {s['moved']} of {s['accounts']} accounts change owner, carrying ${s['pipeline_moved']:,} of pipeline.",
        f"- {s['conflicts']} accounts had two rules in conflict.",
        f"- Families with more than one owner: {s['split_families_before']} before, {s['split_families_after']} after.",
        "", "## Moves",
    ]
    moves = [f"- {r['name']}: {r['owner'] or 'unowned'} to {r['new_owner'] or 'unowned'} ({r['rule_title'].lower()})"
             for r in rows if r["moved"]]
    return "\n".join(lines + (moves or ["- None."])) + "\n"
