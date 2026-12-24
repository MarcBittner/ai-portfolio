"""Chooses the work: which workloads can go inside the hours there are, and what one more hour would buy."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import combinations

from .assess import Assessment, Fix, Path, Requirement, assess
from .estate import SHARED, Estate, workload_of
from .graph import grants
from .register import Register, Specialist, Workload
from .rules import CONTROL, RULES, change_for

EXACT_UP_TO = 12
EPS = 1e-9


@dataclass
class Solution:
    ship: set[str] = field(default_factory=set)
    fixes: set[str] = field(default_factory=set)
    exact: bool = True


def working_days(start: date, end: date) -> int:
    return sum((start + timedelta(days=i)).weekday() < 5 for i in range((end - start).days))


def capacity(reg: Register) -> dict[str, float]:
    weeks = working_days(reg.as_of, reg.cutover) / 5
    return {t.discipline: round(t.hours_per_week * weeks, 1) for t in reg.team}


def used(chosen: Iterable[str], fixes: dict[str, Fix]) -> dict[str, float]:
    out: dict[str, float] = {}
    for f in chosen:
        out[fixes[f].discipline] = out.get(fixes[f].discipline, 0) + fixes[f].hours
    return out


def cheapest(needs: list[Requirement], fixes: dict[str, Fix], limit: dict[str, float] | None, cut: list[bool] | None = None) -> set[str] | None:
    """The fewest hours that meet every need inside the limit, by branch and bound. `cut` is filled when the search stops early."""
    needs = sorted(needs, key=lambda n: len(n.options))
    if limit is not None:
        # Work with no alternative is due in any plan. If that alone breaks the limit, there is nothing to search.
        forced = {n.options[0] for n in needs if len(n.options) == 1}
        if any(spent > limit.get(d, 0) + EPS for d, spent in used(forced, fixes).items()):
            return None
    best: tuple[float, set[str]] | None = None
    steps = 0

    def go(i: int, chosen: set[str], hours: float) -> None:
        nonlocal best, steps
        steps += 1
        if best and hours >= best[0]:
            return
        if steps > 20000:
            if cut is not None:
                cut.append(True)
            return
        while i < len(needs) and chosen & set(needs[i].options):
            i += 1
        if i == len(needs):
            best = (hours, set(chosen))
            return
        for option in sorted(set(needs[i].options), key=lambda o: (fixes[o].hours, o)):
            fix = fixes[option]
            if limit is not None:
                spent = used(chosen, fixes).get(fix.discipline, 0)
                if spent + fix.hours > limit.get(fix.discipline, 0) + EPS:
                    continue
            go(i + 1, chosen | {option}, hours + fix.hours)

    go(0, set(), 0)
    return best[1] if best else None


def with_needs(names: set[str], workloads: dict[str, Workload]) -> set[str]:
    """Drop every workload that depends on one which is not going."""
    names = set(names)
    while True:
        out = {n for n in names if all(d in names or d not in workloads for d in (workloads[n].needs if n in workloads else []))}
        if out == names:
            return names
        names = out


def solve(
    needs: list[Requirement],
    fixes: dict[str, Fix],
    limit: dict[str, float],
    workloads: list[Workload],
    must: set[str] | None = None,
    held: set[str] | None = None,
) -> Solution:
    must, held = must or set(), held or set()
    known = {w.name: w for w in workloads}
    allowed = with_needs(set(known) - held, known)
    # Shared resources go with everything, so what they need counts for every workload.
    needs = [Requirement(n.id, n.workloads - {SHARED}, n.options) for n in needs]
    touched = {w for n in needs for w in n.workloads}
    free = allowed - touched
    tricky = sorted(allowed & touched)

    def score(ship: set[str]) -> tuple[int, float, int]:
        return len(ship & must), sum(known[n].weekly_cost for n in ship), len(ship)

    cut: list[bool] = []

    def attempt(ship: set[str]) -> set[str] | None:
        return cheapest([n for n in needs if n.workloads <= ship], fixes, limit, cut)

    def alone(name: str) -> set[str]:
        group, todo = set(), [name]
        while todo:
            n = todo.pop()
            if n not in group:
                group.add(n)
                todo += [d for d in known[n].needs if d in known]
        return group

    # More workloads never need less work, so what does not fit by itself cannot fit in company.
    tricky = [n for n in tricky if attempt(alone(n)) is not None]

    if len(tricky) <= EXACT_UP_TO:
        choices = {frozenset(with_needs(free | set(c), known)) for size in range(len(tricky) + 1) for c in combinations(tricky, size)}
        ranked = sorted(choices, key=lambda c: (score(set(c)), sorted(c)), reverse=True)
        best: Solution | None = None
        for ship in ranked:
            if best and score(set(ship)) < score(best.ship):
                break
            done = attempt(set(ship))
            if done is not None and (best is None or sum(fixes[f].hours for f in done) < sum(fixes[f].hours for f in best.fixes)):
                best = Solution(set(ship), done)
        best = best or Solution()
        best.exact = not cut
        return best

    ship = with_needs(free, known)
    done = attempt(ship)
    if done is None:
        return Solution(exact=False)
    for name in sorted(tricky, key=lambda n: (n not in must, -known[n].weekly_cost, n)):
        bigger = with_needs(ship | free | {name}, known)
        if name in bigger and (more := attempt(bigger)) is not None:
            ship, done = bigger, more
    return Solution(ship, done, exact=False)


def patched(estate: Estate, reg: Register, chosen: set[str], fixes: dict[str, Fix]) -> tuple[Estate, Register]:
    after = estate.copy()
    designs = list(reg.designs)
    for fid in sorted(chosen):
        fix = fixes[fid]
        rule, _, rest = fid.partition("|")
        if fix.design:
            designs.append(fix.design)
        elif fix.control:
            target = after.at(fix.control.address)
            if target:
                target.set(fix.control.field, fix.control.equals)
        elif change := change_for(rule, rest.split("|")[0], after, reg):
            change.apply(after)
    return after, reg.model_copy(update={"designs": designs})


def names_of(estate: Estate, reg: Register) -> list[Workload]:
    listed = {w.name for w in reg.workloads}
    found = [Workload(name=n) for n in estate.workloads if n not in listed]
    if not reg.workloads and not found:
        found = [Workload(name=SHARED)]
    return [*reg.workloads, *found]


@dataclass
class Plan:
    solution: Solution
    needs: list[Requirement]
    fixes: dict[str, Fix]
    verified: bool


def plan_for(estate: Estate, reg: Register, first: Assessment | None = None) -> Plan:
    """Solve, apply the fixes to a copy, check that copy, and solve again with anything a fix brought up."""
    workloads = names_of(estate, reg)
    a = first or assess(estate, reg)
    needs, fixes = list(a.requirements), dict(a.fixes)
    must = {w.name for w in reg.workloads if w.call == "must"}
    held = {w.name for w in reg.workloads if w.call == "hold"}
    solution = Solution()
    for _ in range(6):
        solution = solve(needs, fixes, capacity(reg), workloads, must, held)
        after, reg_after = patched(estate, reg, solution.fixes, fixes)
        if estate.kind == "plan":
            after = after.without({w.name for w in workloads} - solution.ship)
        again = assess(after, reg_after)
        missed = [n for n in again.requirements if n.workloads - {SHARED} <= solution.ship]
        if not missed:
            return Plan(solution, needs, fixes, True)
        seen = {n.id for n in needs}
        for n in missed:
            # A need that comes back although its fix was applied cannot be met by that fix.
            needs.append(Requirement(n.id, n.workloads, [] if n.id in seen else n.options))
        for fid, fix in again.fixes.items():
            fixes.setdefault(fid, fix)
    return Plan(Solution(exact=False), needs, fixes, False)


def blocked_now(a: Assessment, workloads: list[Workload], held: set[str]) -> dict[str, list[str]]:
    """Workloads that may not go as the export stands, with the ids that stop them."""
    stops: dict[str, list[str]] = {}
    paths = {p.id: p for p in a.paths}
    names = [w.name for w in workloads]
    for n in a.requirements:
        owners = n.workloads
        if n.id in paths and len(n.workloads) > 1:
            # Before anything is deployed, the path belongs to whoever holds the exceptions, not to the data behind it.
            owners = frozenset(h.workload for h in paths[n.id].hops if h.status != "design")
        for name in names if owners <= {SHARED} else owners:
            stops.setdefault(name, []).append(n.id)
    for name in held:
        stops.setdefault(name, []).append("CALL")
    changed = True
    while changed:
        changed = False
        for w in workloads:
            for d in w.needs:
                if d in stops and f"NEEDS|{d}" not in stops.get(w.name, []):
                    stops.setdefault(w.name, []).append(f"NEEDS|{d}")
                    changed = True
    return stops


def hours(value: float) -> str:
    return f"{value:g} h"


def held_reason(name: str, plan: Plan, workloads: dict[str, Workload], limit: dict[str, float]) -> str:
    w = workloads[name]
    if w.call == "hold":
        return "You set it to hold."
    ship = plan.solution.ship
    waiting = [d for d in w.needs if d in workloads and d not in ship]
    needs = [n for n in plan.needs if n.workloads - {SHARED} <= ship | {name} and (name in n.workloads or n.workloads <= {SHARED})]
    if any(not n.options for n in needs):
        first = next(n for n in needs if not n.options).id.split("|")[0]
        return f"{RULES[first].title}. {RULES[first].why}" if first in RULES else "No change in the export closes this path."
    done = plan.solution.fixes
    work = cheapest([n for n in needs if not done & set(n.options)], plan.fixes, None) or set()
    spent = used(done, plan.fixes)
    short = []
    for discipline, need in used(work, plan.fixes).items():
        have = limit.get(discipline, 0)
        left = have - spent.get(discipline, 0)
        if need > left + EPS:
            rest = f", {hours(round(left, 1))} left after the other work" if spent.get(discipline) else ""
            short.append(f"{hours(need)} of {discipline} needed, {hours(have)} before cutover{rest}")
    if short:
        return "; ".join(short) + "."
    if waiting:
        return f"Needs {', '.join(waiting)}, which waits."
    return "Its hours are better spent on other workloads."


def total_cost(ship: set[str], workloads: list[Workload], reg: Register) -> float:
    """Cost of running the old side, from the planned cutover until each workload has moved."""
    late = max(0, (reg.cutover - reg.planned_cutover).days)
    wait = max(late, (reg.next_wave - reg.planned_cutover).days)
    return round(sum(w.weekly_cost * (late if w.name in ship else wait) / 7 for w in workloads), 2)


def path_view(p: Path) -> dict:
    return {
        "id": p.id,
        "entry": p.entry,
        "target": p.target,
        "what": p.what,
        "verdict": p.verdict,
        "exceptions": p.exceptions,
        "exploited": p.exploited,
        "hops": [{"to": h.to, "text": h.text, "address": h.address, "status": h.status, "exception": h.exception} for h in p.hops],
    }


def title_of(fid: str) -> str:
    rule = fid.split("|")[0]
    return RULES[rule].title if rule in RULES else CONTROL.title


def check_agreed(estate: Estate, reg: Register, a: Assessment) -> list[dict]:
    still = {f.id for f in a.findings if f.open}
    broken = {e.id for e in reg.exceptions if any(f.exception == e.id and f.problem for f in a.findings)}
    # Routes differ once a grant moves, so paths are compared by where they start and end.
    live = {f"{p.entry}>{p.target}": p for p in a.paths if p.verdict in {"combined", "unapproved"}}
    out = []
    for item in reg.agreed:
        rule, _, rest = item.id.partition("|")
        address = next((e.address for e in reg.exceptions if rule == "CONTROL" and e.id == rest), rest)
        owner = workload_of(address)
        path = next((live[c] for c in item.closes if c in live), None)
        if owner != SHARED and owner not in estate.workloads:
            state, detail = "not done", f"Nothing is deployed for {owner}."
        elif item.id in still or (rule == "CONTROL" and rest in broken):
            state, detail = "not done", "The export still shows it."
        elif path:
            hop = next((h for h in path.hops if h.status == "unapproved"), path.hops[-1])
            state, detail = "path still open", f"The old setting is gone, but {path.entry} still reaches {path.target} through {hop.address}."
        else:
            state, detail = "confirmed", "The export shows the change."
        out.append({"id": item.id, "text": item.text, "state": state, "detail": detail})
    return out


def advise(estate: Estate, reg: Register) -> dict:
    a = assess(estate, reg)
    workloads = names_of(estate, reg)
    known = {w.name: w for w in workloads}
    held = {w.name for w in reg.workloads if w.call == "hold"}
    stops = blocked_now(a, workloads, held)
    plan = plan_for(estate, reg, a)
    ship, chosen, fixes = plan.solution.ship, plan.solution.fixes, plan.fixes
    limit = capacity(reg)
    spent = used(chosen, fixes)
    findings = {f.id: f for f in a.findings}
    paths = {p.id: p for p in a.paths}
    designs = {d.workload: d for d in reg.designs}

    def reason(rid: str) -> dict:
        if rid == "CALL":
            return {"text": "You set it to hold.", "detail": ""}
        if rid.startswith("NEEDS|"):
            return {"text": f"Needs {rid[6:]}, which may not go", "detail": ""}
        if rid in paths:
            p = paths[rid]
            text = f"{' and '.join(p.exceptions)} together open a path to {p.target}" if p.verdict == "combined" else f"{p.entry} is live and reaches {p.target}"
            return {"text": text, "detail": " > ".join(["internet", *(h.to for h in p.hops)])}
        f = findings[rid]
        return {"text": f.problem or RULES[f.rule].title, "detail": f"{f.evidence} ({f.address})"}

    rows = []
    for w in workloads:
        reasons = {r["text"]: r for r in map(reason, stops.get(w.name, []))}
        d = designs.get(w.name)
        conditions = []
        for c in d.conditions if d else []:
            broken = [f for f in a.findings if f.rule == c.rule and f.workload == w.name]
            state = "met" if not broken else "missed" if any(f.open for f in broken) else "excepted"
            conditions.append({"threat": c.threat, "text": c.text, "rule": c.rule, "state": state, "evidence": "; ".join(f.evidence for f in broken) or f"no {c.rule} finding in this export"})
        rows.append(
            {
                "name": w.name,
                "about": w.about,
                "source": w.source,
                "weekly_cost": w.weekly_cost,
                "needs": w.needs,
                "call": w.call,
                "now": "hold" if w.name in stops else "go",
                "reasons": list(reasons.values()),
                "plan": "go" if w.name in ship else "hold",
                "plan_reason": "" if w.name in ship else held_reason(w.name, plan, known, limit),
                "design": {"approved": d.approved, "public": d.public, "access": d.access, "onprem": d.onprem, "conditions": conditions} if d else None,
                "findings": [
                    {
                        "rule": f.rule,
                        "title": RULES[f.rule].title,
                        "why": RULES[f.rule].why,
                        "refs": RULES[f.rule].refs,
                        "address": f.address,
                        "evidence": f.evidence,
                        "open": f.open,
                        "exception": f.exception,
                        "problem": f.problem,
                        "draft": fixes[f.id].design.model_dump(mode="json") if f.rule == "REVIEW" else None,
                    }
                    for f in a.findings
                    if f.workload == w.name
                ],
            }
        )

    work = []
    for fid in sorted(chosen, key=lambda f: (fixes[f].discipline, -fixes[f].hours, f)):
        fix = fixes[fid]
        serves = [n for n in plan.needs if fid in n.options and n.workloads - {SHARED} <= ship]
        closes = list(dict.fromkeys(f"{paths[n.id].entry}>{paths[n.id].target}" for n in serves if n.id in paths))
        # A fix may also cut a path that is open through this very finding.
        closes += [k for p in a.paths if p.verdict in {"combined", "unapproved"} and any(h.fix == fid for h in p.hops) and (k := f"{p.entry}>{p.target}") not in closes]
        subject = fid.partition("|")[2]
        owner = next((e.address for e in reg.exceptions if fid == f"CONTROL|{e.id}"), subject)
        work.append(
            {
                "id": fid,
                "title": title_of(fid),
                "discipline": fix.discipline,
                "hours": fix.hours,
                "change": fix.change,
                "terraform": fix.terraform,
                "address": owner.split("|")[0],
                "closes": list(dict.fromkeys(closes)),
                "design": fix.design.model_dump(mode="json") if fix.design else None,
            }
        )

    exposed = [p for p in a.paths if estate.kind == "state" and p.verdict in {"combined", "unapproved"}]
    return {
        "kind": estate.kind,
        "wave": reg.wave,
        "as_of": reg.as_of,
        "cutover": reg.cutover,
        "working_days": working_days(reg.as_of, reg.cutover),
        "workloads": rows,
        "paths": [path_view(p) for p in sorted(a.paths, key=lambda p: ["combined", "unapproved", "review", "exception", "designed"].index(p.verdict))],
        "plan": {
            "ship": [w.name for w in workloads if w.name in ship],
            "hold": [w.name for w in workloads if w.name not in ship],
            "work": work,
            "hours": sum(fixes[f].hours for f in chosen),
            "verified": plan.verified,
            "exact": plan.solution.exact,
            "cost": total_cost(ship, workloads, reg),
        },
        "team": [{"discipline": t.discipline, "per_week": t.hours_per_week, "available": limit[t.discipline], "used": spent.get(t.discipline, 0)} for t in reg.team],
        "marginal": marginal(plan, reg, workloads),
        "dates": dates(estate, reg, workloads, plan),
        "agreed": check_agreed(estate, reg, a),
        "watch": [vars(w) for w in sorted(a.watch, key=lambda w: w.due)],
        "unscanned": a.unscanned,
        "exposed": sorted({p.entry for p in exposed}),
        "not_read": sorted({r.type for r in estate.resources if r.type not in READ}),
        "custom_roles": sorted({x.role for x in grants(estate) if "/roles/" in x.role}),
        "read": sum(r.type in READ for r in estate.resources),
        "resources": len(estate.resources),
        "truncated": a.truncated,
    }


def marginal(plan: Plan, reg: Register, workloads: list[Workload]) -> list[dict]:
    """For each specialist, the smallest extra hours a week that let more value go."""
    must = {w.name for w in reg.workloads if w.call == "must"}
    held = {w.name for w in reg.workloads if w.call == "hold"}
    limit = capacity(reg)
    weeks = working_days(reg.as_of, reg.cutover) / 5
    base = total_cost(plan.solution.ship, workloads, reg)
    out = []
    if not plan.solution.exact:
        return out

    def ship_with(t: Specialist, extra: int) -> set[str]:
        more = limit | {t.discipline: round((t.hours_per_week + extra) * weeks, 1)}
        return solve(plan.needs, plan.fixes, more, workloads, must, held).ship

    for t in reg.team:
        # More hours never save less, so a specialist whose eight hours save nothing needs no closer look.
        if total_cost(ship_with(t, 8), workloads, reg) >= base:
            continue
        for extra in range(1, 9):
            ship = ship_with(t, extra)
            saves = base - total_cost(ship, workloads, reg)
            if saves > 0:
                out.append({"discipline": t.discipline, "extra": extra, "adds": sorted(ship - plan.solution.ship), "drops": sorted(plan.solution.ship - ship), "saves": saves})
                break
    return sorted(out, key=lambda m: -m["saves"] / m["extra"])


def dates(estate: Estate, reg: Register, workloads: list[Workload], plan: Plan) -> list[dict]:
    options = sorted({reg.cutover, reg.planned_cutover, reg.planned_cutover + timedelta(days=7), reg.planned_cutover + timedelta(days=14)})
    out = []
    for day in options:
        if day < reg.as_of or day > reg.next_wave:
            continue
        moved = reg.model_copy(update={"cutover": day})
        ship = plan.solution.ship if day == reg.cutover else plan_for(estate, moved).solution.ship
        lapsed = [e.id for e in reg.exceptions if not e.withdrawn and reg.planned_cutover <= e.expires < day]
        out.append(
            {
                "cutover": day.isoformat(),
                "current": day == reg.cutover,
                "go": len(ship),
                "hold": [w.name for w in workloads if w.name not in ship],
                "lapsed": lapsed,
                "cost": total_cost(ship, workloads, moved),
            }
        )
    return out


READ = {
    "google_cloud_run_v2_service",
    "google_compute_instance",
    "google_container_cluster",
    "google_container_node_pool",
    "google_storage_bucket",
    "google_sql_database_instance",
    "google_secret_manager_secret",
    "google_bigquery_dataset",
    "google_service_account",
    "google_service_account_key",
    "google_compute_firewall",
    "google_compute_router",
    "google_compute_interconnect_attachment",
    "google_compute_vpn_tunnel",
    "google_compute_ha_vpn_gateway",
    "google_compute_vpn_gateway",
    "google_compute_region_network_endpoint_group",
    "google_compute_backend_service",
    "google_access_context_manager_service_perimeter",
    "google_project",
    "google_project_iam_audit_config",
} | {
    f"google_{scope}_iam_{form}"
    for scope in ("project", "folder", "organization", "service_account", "storage_bucket", "cloud_run_v2_service", "secret_manager_secret", "bigquery_dataset")
    for form in ("member", "binding", "policy")
}
