"""The cheapest changes that leave no way from the stolen workloads to the crown jewels."""
import difflib
import math
from dataclasses import dataclass
from datetime import timedelta
from itertools import combinations

from .change import PERSON, apply_ops, broad, diff_texts, leaves, own_identities, replay
from .graph import acts, build, grants, like, route, uses
from .load import BadInput, World

DAYS = {"unused": 0.5, "narrow": 1, "approve": 2, "split": 3}
MAX_STEPS = 3000


@dataclass(frozen=True)
class Ask:
    stolen: frozenset | set
    window: int
    days: float
    approvals: float


class _Search:
    def __init__(self, world: World, ask: Ask):
        self.world, self.ask = world, ask
        self.end = max(u.day for u in world.log)
        self.rows = [u for u in world.log if u.day > self.end - timedelta(days=ask.window)]
        self.weeks = max(1.0, min(ask.window, (self.end - min(u.day for u in world.log)).days + 1) / 7)
        self.edges = build(world)
        self.starts = {f"wl:{s}" for s in ask.stolen}
        self.grants = grants(world)
        owned = {w: own_identities(world, w) for w in world.workloads}
        self.used, self.jobs = {}, {}
        for gid, g in self.grants.items():
            mine = [u for u in self.rows if u.identity in g.holders and uses(world, g, u.action, u.resource)]
            self.used[gid] = mine
            self.jobs[gid] = {u.workload for u in mine if u.workload not in ask.stolen and u.identity in owned.get(u.workload, ())
                              and not world.workloads[u.workload].reads_untrusted}
        self.ways = {(e, g): self.way(e, g) for e in self.edges for g, *_ in e.needs}
        self.steps, self.exact = 0, True

    def kept(self, gid, how) -> list:
        return [u for u in self.used[gid] if not leaves(u, how)]

    def blockers(self, edge, gid) -> list:
        """Uses in the log that would keep this step open, because an exact permission still has to allow them."""
        return [u for u in self.used[gid] for g, actions, resource in edge.needs if g == gid
                and any(acts(a, u.action) for a in actions) and (resource == "*" or like(broad(u.resource), resource))]

    def way(self, edge, gid) -> frozenset | None:
        """What has to move off the permission so that removing the rest closes this step. None if it cannot."""
        how = set()
        for u in self.blockers(edge, gid):
            if u.workload.startswith(PERSON):
                how.add("approve")
            elif u.workload in self.jobs[gid]:
                how.add(f"split {u.workload}")
            else:
                return None
        return frozenset(how)

    def one_cost(self, gid, how) -> float:
        base = DAYS["narrow"] if self.kept(gid, how) else DAYS["unused"]
        return base + DAYS["approve"] * ("approve" in how)

    def cost(self, ops) -> tuple[float, float]:
        """Engineer days, and approvals a week. Moving one job counts once, however many permissions it takes along."""
        jobs = {m for how in ops.values() for m in how if m.startswith("split ")}
        asked = {u for gid, how in ops.items() if "approve" in how for u in self.used[gid] if u.workload.startswith(PERSON)}
        days = sum(self.one_cost(g, h) for g, h in ops.items()) + DAYS["split"] * len(jobs)
        return days, sum(u.count for u in asked) / self.weeks

    def gone(self, ops):
        def check(e):
            return any(g in ops and (way := self.ways[e, g]) is not None and way <= ops[g] for g, *_ in e.needs)
        return check

    def proven(self, ops, goals) -> bool:
        new, _ = apply_ops(self.world, ops, self.rows)
        return route(build(new), self.starts, goals) is None

    def cheapest(self, jewels, days: float, approvals: float) -> dict | None:
        goals = {f"jewel:{j}" for j in jewels}
        best, seen = [None, (float("inf"), 0, 0)], set()

        def go(ops):
            key = frozenset(ops.items())
            if key in seen:
                return
            seen.add(key)
            self.steps += 1
            if self.steps > MAX_STEPS:
                self.exact = False
                return
            spent, asked = self.cost(ops)
            if spent > days or asked > approvals or (spent, asked, len(ops)) >= best[1]:
                return
            path = route(self.edges, self.starts, goals, self.gone(ops))
            if path is None:
                # The steps were judged one by one. The changed files have the last word.
                if self.proven(ops, goals):
                    best[:] = ops, (spent, asked, len(ops))
                return
            tries = []
            for e in path:
                for gid, *_ in e.needs:
                    way = self.ways[e, gid]
                    if way is not None:
                        nxt = {**ops, gid: way | ops.get(gid, frozenset())}
                        tries.append((self.cost(nxt), nxt))
            for _, nxt in sorted(tries, key=lambda t: t[0]):
                go(nxt)

        go({})
        return best[0]


def _evidence(search: _Search, gid) -> str:
    used = search.used[gid]
    if not used:
        return f"Nobody used it in the {search.ask.window} days looked at."
    who = {}
    for u in used:
        who.setdefault(u.workload, set()).add(u.day)
    return "; ".join(f"{w} used it on {len(d)} day{'s' * (len(d) > 1)}" for w, d in sorted(who.items())) + "."


def _what(search: _Search, gid, how) -> str:
    kept, jobs = search.kept(gid, how), sorted(m[6:] for m in how if m.startswith("split "))
    out = []
    if jobs:
        out.append(f"Move {' and '.join(jobs)} to a namespace, an account and a role of its own.")
    if "approve" in how:
        out.append("Move it to a role that a person gets for a short time after approval.")
    targets = sorted({broad(u.resource).rsplit(":", 1)[-1] for u in kept})
    out.append(f"Keep only {', '.join(sorted({u.action for u in kept}))} on {', '.join(targets)}." if kept
               else "Delete the old permission.")
    return " ".join(out)


def _steps(search: _Search, path, ops) -> list[dict]:
    """Each step of a way, with the change that takes it away."""
    def cut(e):
        return next((search.grants[g].name for g, *_ in e.needs if g in ops and (way := search.ways.get((e, g))) is not None
                     and way <= ops[g]), None)
    return [{"says": e.says, "cut": cut(e)} for e in path or []]


def _tidy_everything(search: _Search, at_risk) -> dict:
    """The usual clean-up, for comparison: every permission cut down to what was used, nothing moved."""
    ops = dict.fromkeys(search.grants, frozenset())
    edges = build(apply_ops(search.world, ops, search.rows)[0])
    return {"days": search.cost(ops)[0], "permissions": len(ops),
            "open": [j for j in at_risk if route(edges, search.starts, {f"jewel:{j}"})]}


def plan(world: World, ask: Ask) -> dict:
    unknown = sorted(set(ask.stolen) - world.workloads.keys())
    if unknown:
        raise BadInput(f"{unknown[0]} is not a workload in the cluster files.")
    s = _Search(world, ask)
    before = {j: route(s.edges, s.starts, {f"jewel:{j}"}) for j in world.jewels}
    at_risk = [j for j, p in before.items() if p]
    weight = {j: world.jewels[j]["weight"] for j in world.jewels}

    whole = s.cheapest(at_risk, float("inf"), ask.approvals) if at_risk else {}
    ops = whole
    if whole is None or s.cost(whole)[0] > ask.days:
        ops = {}
        sets = [c for n in range(len(at_risk), 0, -1) for c in combinations(at_risk, n)]
        for chosen in sorted(sets, key=lambda c: (-sum(weight[j] for j in c), len(c))):
            got = s.cheapest(chosen, ask.days, ask.approvals)
            if got is not None:
                ops = got
                break
    freer = s.cheapest(at_risk, float("inf"), float("inf")) if whole is None else None
    new, moved = apply_ops(world, ops, s.rows)
    after_edges = build(new)
    days, asked = s.cost(ops)
    first = min(u.day for u in world.log)
    rows = [{**r, "last": r["last"].isoformat(), "days_ago": (s.end - r["last"]).days} for r in replay(new, world.log, moved)]
    # What the log shows but the files never allowed is a gap in the input, not an effect of the plan.
    never = {(r["workload"], r["identity"], r["action"], r["resource"])
             for r in replay(world, world.log, {"split": {}, "now": {}, "approve": {}}) if r["effect"] == "stops"}
    for r in rows:
        if r["effect"] == "stops" and (r["workload"], r["identity"], r["action"], r["resource"]) in never:
            r["effect"] = "unknown"
    jewels = []
    for j, path in sorted(before.items(), key=lambda kv: -weight[kv[0]]):
        jewel = world.jewels[j]
        needed = sorted({u.workload for u in s.rows if u.workload in ask.stolen and u.resource == jewel["resource"]
                         and u.action in jewel["actions"]})
        jewels.append({"name": j, "weight": weight[j], "before": _steps(s, path, ops), "needed_by_stolen": needed,
                       "after": _steps(s, route(after_edges, s.starts, {f"jewel:{j}"}), {})})
    closed = [j["name"] for j in jewels if j["before"] and not j["after"]]

    def without(gid):
        rest = s.gone({g: h for g, h in ops.items() if g != gid})
        return [j for j in closed if route(s.edges, s.starts, {f"jewel:{j}"}, rest)]
    changes = [{"name": s.grants[g].name, "owner": s.grants[g].owner, "how": sorted({m.split()[0] for m in h}) or ["narrow"],
                "text": s.grants[g].text,
                "what": _what(s, g, h), "evidence": _evidence(s, g), "without": without(g),
                "days": s.cost({g: h})[0]} for g, h in ops.items()]
    changes.sort(key=lambda c: (c["owner"], -c["days"]))
    return {
        "jewels": jewels, "changes": changes, "days": days, "approvals": round(asked, 2), "replay": rows,
        "stopped": [r for r in rows if r["effect"] == "stops"], "warnings": world.warnings, "exact": s.exact,
        "tidy": _tidy_everything(s, at_risk) if at_risk else None,
        "needs_approvals": None if freer is None else math.ceil(s.cost(freer)[1] * 2) / 2,
        "all_closed": None if whole is None else {"days": s.cost(whole)[0], "changes": len(whole),
                                                       "stops_nothing": ask.window >= (s.end - first).days + 1},
        "log": {"first": first.isoformat(), "last": s.end.isoformat(), "days": (s.end - first).days + 1},
        "diffs": [{"name": n, "diff": "\n".join(difflib.unified_diff(a.splitlines(), b.splitlines(), "today", "after", n=2,
                                                                     lineterm=""))} for n, a, b in diff_texts(world, new)],
        "_ops": ops, "_rows": s.rows, "_new": new,
    }
