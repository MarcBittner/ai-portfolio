"""Stabilisation plan for business systems. All figures are made up."""

from itertools import combinations

SEV2_WEIGHT, FAILED_CHANGE_WEIGHT, QUARTERS = 0.25, 0.1, 4
STOPPED_SHARE = 0.1

# id: name, people affected, severe incidents, lesser incidents, failed changes (all a quarter), hours to restore
SYSTEMS = {
    "hr": ("HR and payroll suite", 900, 2, 9, 6, 6.0),
    "ledger": ("Finance ledger", 120, 1, 6, 4, 8.0),
    "crm": ("Sales CRM", 450, 2, 14, 9, 3.0),
    "feeds": ("Integration feeds between applications", 700, 4, 22, 11, 5.0),
    "warehouse": ("Data warehouse overnight loads", 300, 3, 18, 7, 7.0),
    "signin": ("Sign-in and access", 2000, 1, 5, 2, 2.0),
}

# id: label, system, one-off cost, team-quarters, needs, cut in incidents, cut in restore time, cut in failed changes
WORK = {
    "monitor": ("Alerting and owners for every integration feed", "feeds", 90_000, 1, (), 0.25, 0.40, 0.0),
    "replay": ("Retry and replay for failed feed messages", "feeds", 160_000, 2, ("monitor",), 0.45, 0.30, 0.0),
    "contracts": ("Agreed data layouts between source systems and warehouse", "warehouse", 120_000, 2, (), 0.40, 0.0, 0.30),
    "rerun": ("Restartable overnight loads with a morning check", "warehouse", 80_000, 1, (), 0.10, 0.55, 0.0),
    "hrtest": ("Automated tests before each HR and payroll release", "hr", 140_000, 2, (), 0.15, 0.0, 0.60),
    "crmgate": ("One change gate and rollback step for the CRM", "crm", 40_000, 1, (), 0.10, 0.20, 0.50),
    "crmtidy": ("Retire unused CRM customisations", "crm", 110_000, 2, ("crmgate",), 0.35, 0.0, 0.20),
    "close": ("Month-end close runbook and standby", "ledger", 50_000, 1, (), 0.0, 0.50, 0.20),
    "failover": ("Tested second route for sign-in", "signin", 130_000, 1, (), 0.50, 0.40, 0.0),
    "triage": ("AI-assisted ticket triage with a person approving", "hr", 70_000, 1, (), 0.0, 0.25, 0.0),
    "vendor": ("Restore-time terms in the HR vendor contract", "hr", 20_000, 1, (), 0.0, 0.15, 0.0),
    "upgrade": ("Move the ledger off its unsupported version", "ledger", 310_000, 4, ("close",), 0.45, 0.0, 0.30),
}

DEFAULTS = {"budget": 750_000, "teams": 3, "hour_cost": 45}

# support site: name, shift start (UTC hour), hours on shift
SITES = {"us": ("US", 14, 9), "in": ("India", 4, 9), "cn": ("China", 1, 9), "ph": ("Philippines", 0, 9)}


def hours_lost(system, work=()):
    """Person-hours a quarter lost to one system once the given work is done."""
    _, people, sev1, sev2, failed, restore = system
    for w in work:
        _, _, _, _, _, less_incidents, less_time, less_failed = WORK[w]
        sev1, sev2 = sev1 * (1 - less_incidents), sev2 * (1 - less_incidents)
        restore *= 1 - less_time
        failed *= 1 - less_failed
    return STOPPED_SHARE * people * restore * (sev1 + SEV2_WEIGHT * sev2 + FAILED_CHANGE_WEIGHT * failed)


def schedule(chosen, teams):
    """{work: (first quarter, last quarter)}, or None if it does not fit 2027. One team per item, after what it needs is finished."""
    free = [teams] * QUARTERS
    done = {}
    todo = [w for w in WORK if w in chosen]
    while todo:
        ready = [w for w in todo if all(n in done for n in WORK[w][4])]
        if not ready:
            return None
        # longest chain first, so short items fill the gaps
        w = max(ready, key=lambda x: (WORK[x][3] + sum(WORK[y][3] for y in todo if x in WORK[y][4]), WORK[x][3]))
        after = max((done[n][1] for n in WORK[w][4]), default=0)
        slots = [q for q in range(after, QUARTERS) if free[q] > 0][: WORK[w][3]]
        if len(slots) < WORK[w][3]:
            return None
        for q in slots:
            free[q] -= 1
        done[w] = (slots[0] + 1, slots[-1] + 1)
        todo.remove(w)
    return done


def avoided(systems, done):
    """(person-hours avoided during 2027, person-hours avoided each quarter once all is done)."""
    def at(q):
        return sum(hours_lost(s, ()) - hours_lost(s, [w for w, (_, end) in done.items() if end < q and WORK[w][1] == k]) for k, s in systems.items())
    return sum(at(q) for q in range(1, QUARTERS + 1)), at(QUARTERS + 1)


def best(systems, budget, teams):
    """The affordable, schedulable set that avoids the most lost hours in 2027 and the four quarters after it."""
    top, pick = (0.0, 0), ()
    for n in range(1, len(WORK) + 1):
        for chosen in combinations(WORK, n):
            cost = sum(WORK[w][2] for w in chosen)
            if cost > budget or sum(WORK[w][3] for w in chosen) > teams * QUARTERS:
                continue
            done = schedule(chosen, teams)
            if done is None:
                continue
            in_year, run_rate = avoided(systems, done)
            score = (round(in_year + QUARTERS * run_rate, 3), -cost)
            if score > top:
                top, pick = score, chosen
    return list(pick)


def plan(systems, chosen, budget, teams, hour_cost):
    missing = [f"{WORK[w][0]} needs: {WORK[n][0]}" for w in chosen for n in WORK[w][4] if n not in chosen]
    cost = sum(WORK[w][2] for w in chosen)
    done = None if missing else schedule(chosen, teams)
    problems = list(missing)
    if cost > budget:
        problems.append(f"${cost - budget:,} over budget")
    if done is None and not missing:
        problems.append("does not fit 2027 with this many teams")
    in_year, run_rate = avoided(systems, done or {})
    ranked = sorted(
        ({"id": k, "name": s[0], "lost_now": round(hours_lost(s)), "lost_after": round(hours_lost(s, [w for w in (done or {}) if WORK[w][1] == k]))} for k, s in systems.items()),
        key=lambda r: -r["lost_now"],
    )
    return {
        "chosen": list(chosen), "cost": cost, "problems": problems,
        "schedule": [{"id": w, "label": WORK[w][0], "from": a, "to": b} for w, (a, b) in sorted((done or {}).items(), key=lambda i: i[1])],
        "systems": ranked, "lost_now": sum(r["lost_now"] for r in ranked), "lost_after": sum(r["lost_after"] for r in ranked),
        "value_2027": round(in_year * hour_cost), "value_a_year": round(run_rate * QUARTERS * hour_cost),
    }


def pieces(n):
    return f"{n} piece{'' if n == 1 else 's'}"


def note(p, budget, teams):
    top = p["systems"][:3]
    lines = [
        "Stabilising business applications and data feeds in 2027 (made-up demonstration figures)",
        f"Today about {p['lost_now']:,} person-hours a quarter are lost. Most: " + ", ".join(f"{r['name']} ({r['lost_now']:,})" for r in top) + ".",
    ]
    if p["problems"]:
        return "\n".join([*lines, "The work ticked cannot be done as it stands: " + "; ".join(p["problems"]) + "."])
    if not p["chosen"]:
        return "\n".join([*lines, "No work is chosen."])
    lines.append(f"Proposed: {pieces(len(p['chosen']))} of work, ${p['cost']:,} of ${budget:,}, {teams} teams.")
    for s in p["schedule"]:
        when = f"Q{s['from']}" if s["from"] == s["to"] else f"Q{s['from']}-Q{s['to']}"
        lines.append(f"- {when}: {s['label']}")
    lines.append(f"After it: about {p['lost_after']:,} person-hours a quarter, worth ${p['value_a_year']:,} a year in time returned (${p['value_2027']:,} of it in 2027).")
    lines.append("To decide: the budget, the teams set aside, and who owns each system.")
    return "\n".join(lines)


def cover(shifts):
    """Which hours of a weekday (UTC) have a support site on shift. shifts: {site: (start, hours)}."""
    on = [sum((h - start) % 24 < length for start, length in shifts.values()) for h in range(24)]
    gap = longest = 0
    for count in on + on:
        gap = 0 if count else gap + 1
        longest = max(longest, min(gap, 24))
    return {"on": on, "uncovered": on.count(0), "longest_gap": longest}
