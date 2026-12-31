"""What still blocks switching a legacy system off, the order of work, and build against buy."""

from .catalog import FILE, LINKS, MISMATCHES, SCRAPE, SHARED, SYSTEMS

LEGACY = [k for k, v in SYSTEMS.items() if v[1] == "legacy"]
# Riskiest first: a scrape breaks silently, a shared database blocks every schema change.
RISK = {SCRAPE: 0, SHARED: 1, FILE: 2}


def dependents(system: str) -> list[str]:
    return sorted(
        (k for k, v in LINKS.items() if v[1] == system and v[3] in RISK),
        key=lambda k: (RISK[LINKS[k][3]], -LINKS[k][4], k),
    )


def schedule(ids: list[str], teams: int) -> list[list[dict]]:
    lanes: list[list[dict]] = [[] for _ in range(teams)]
    ends = [0] * teams
    for i in ids:
        n = ends.index(min(ends))
        weeks = LINKS[i][4]
        lanes[n].append({"id": i, "start": ends[n] + 1, "end": ends[n] + weeks})
        ends[n] += weeks
    return lanes


def contract_gaps(version: str, owner: str, documented: bool) -> list[str]:
    gaps = []
    if not version.strip():
        gaps.append("no version")
    if not owner.strip():
        gaps.append("no owner")
    if not documented:
        gaps.append("no written documentation")
    return gaps


def plan(system: str, version: str, owner: str, documented: bool, moved: list[str], fixed: list[str], teams: int) -> dict:
    if system not in LEGACY:
        raise ValueError(f"system: {system!r} is not one of {', '.join(LEGACY)}")
    deps = dependents(system)
    stray = [m for m in moved if m not in deps]
    if stray:
        raise ValueError(f"moved: {stray[0]!r} does not depend on {system}")
    rules = MISMATCHES[system]
    stray = [f for f in fixed if f not in rules]
    if stray:
        raise ValueError(f"fixed: {stray[0]!r} is not a data rule of {system}")
    gaps = contract_gaps(version, owner, documented)
    if moved and gaps:
        raise ValueError(f"moved: publish the replacement API contract first ({', '.join(gaps)})")
    left = [d for d in deps if d not in moved]
    bad = sum(n for k, (n, *_) in rules.items() if k not in fixed)
    blockers = []
    if gaps:
        blockers.append(f"The replacement API contract has {', '.join(gaps)}.")
    blockers += [
        f"{SYSTEMS[LINKS[d][0]][0]} still gets {LINKS[d][2]} by {LINKS[d][3]}." for d in left
    ]
    if bad:
        blockers.append(f"{bad} records do not match in the conversion trial.")
    lanes = schedule(left, teams)
    weeks = max((lane[-1]["end"] for lane in lanes if lane), default=0)
    return {
        "system": system,
        "name": SYSTEMS[system][0],
        "allowed": not blockers,
        "blockers": blockers,
        "weeks": weeks,
        "schedule": lanes,
        "links": [link(d) | {"moved": d in moved} for d in deps],
        "data": [
            {"id": k, "records": n, "wrong": wrong, "rule": rule, "fixed": k in fixed}
            for k, (n, wrong, rule) in rules.items()
        ],
    }


def link(i: str) -> dict:
    c, p, what, how, weeks, version, owner, documented = LINKS[i]
    api = how not in RISK
    return {
        "id": i,
        "consumer": SYSTEMS[c][0],
        "provider": SYSTEMS[p][0],
        "what": what,
        "how": how,
        "weeks": weeks,
        "gaps": contract_gaps(version or "", owner or "", documented) if api else [],
        "api": api,
    }


def build_or_buy(build_weeks: int, engineers: int, week_cost: int, upkeep_pct: int, license_year: int, setup: int, years: int) -> dict:
    build_start = build_weeks * engineers * week_cost
    build, buy = [], []
    for y in range(1, years + 1):
        build.append(round(build_start * (1 + upkeep_pct / 100 * y)))
        buy.append(setup + license_year * y)
    cheaper = "build" if build[-1] < buy[-1] else "buy"
    flip = next((y + 1 for y in range(years) if (build[y] < buy[y]) != (build[0] < buy[0])), None)
    return {"build": build, "buy": buy, "cheaper": cheaper, "difference": abs(build[-1] - buy[-1]), "changes_in_year": flip}
