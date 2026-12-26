"""Does the approval still hold? Which change broke it, which tests must run again, and what would clear it."""
import hashlib
import json
from datetime import UTC, datetime
from itertools import combinations

from .changes import apply, diff, show
from .design import PERSONAL, Design, clone, dump
from .fixes import repairs
from .rules import STANDARDS, TESTS, WORDS, Reach, findings, keys

MAX_PAIRS = 20
# Only here can a person who approves each run be a repair, so only here do the runs a week count.
PERSON_HELPS = {"stranger_steers", "money_person", "people_decision"}


def needed_tests(d: Design) -> dict[str, dict[str, str]]:
    """The tests a design needs, each with the facts it measures. A result is good only while these facts stay."""
    r = Reach(d)
    models = [k for k, p in d.parts.items() if p.kind == "model"]
    if not models:
        return {}

    base = {f"{k}|{f}": str(getattr(d.parts[k], f)) for k in models for f in ("vendor", "version", "prompt", "task")}
    reads, feeds = {}, _feeds(d, models)
    for x in d.flows:
        if x.dst in feeds:
            reads[f"{x.src}|goes into {x.dst}"] = ", ".join(sorted(m for m in x.marks if m != "needs_personal")) or "as it is"
            if d.parts[x.src].holds:
                reads[f"{x.src}|holds"] = show(d.parts[x.src].holds)
    # A new tool in the model's hands is a new way to be wrong, also when a person approves each run.
    driven = _driven(d, models)
    does = {f"{k}|effect": p.effect for k, p in d.parts.items() if p.kind == "action" and k in driven}
    out = {"quality": {**base, **reads, **does}}
    if any(r.at[k] & {"stranger", "customer"} for k in models):
        acts = {f"{k}|{f}": str(getattr(p, f)) for k, p in d.parts.items() if p.kind == "action" and "by_model" in r.at[k]
                for f in ("effect", "limit", "recipient") if getattr(p, f) is not None}
        texts = {f"{k}|written by": p.written_by for k, p in d.parts.items() if p.kind == "text"}
        held = {f"{k}|sees": show(sorted(r.at[k] & set(WORDS), key=list(WORDS).index)) for k in models if r.at[k] & set(WORDS)}
        out["attack"] = {**base, **reads, **acts, **texts, **held}
    if any(p.kind == "action" and p.effect == "decide" for p in d.parts.values()):
        out["bias"] = {**base, **reads}
    masked = [f for f in d.flows if "masked" in f.marks]
    if masked:
        out["leak"] = {f"{f.src}|masked before {f.dst}": ", ".join(sorted(r.at[f.src] & PERSONAL)) or "nothing" for f in masked}
    return out


def _feeds(d: Design, models: list[str]) -> set[str]:
    """The models and each part that reaches one, also through a rule or another part."""
    out, size = set(models), 0
    while len(out) > size:
        size = len(out)
        out |= {f.src for f in d.flows if f.dst in out}
    return out


def _driven(d: Design, models: list[str]) -> set[str]:
    """The parts that a model's output reaches, whatever control stands on the way."""
    out, size = set(models), 0
    while len(out) > size:
        size = len(out)
        out |= {f.dst for f in d.flows if f.src in out}
    return out


def _because(d: Design, old: Design, was: dict, now: dict) -> list[str]:
    def say(key):
        part, what = key.split("|", 1)
        name = d.called(part) if part in d.parts else old.called(part)
        for prefix in ("goes into ", "masked before "):
            if what.startswith(prefix):
                what = prefix + (d if what.removeprefix(prefix) in d.parts else old).called(what.removeprefix(prefix))
        return name, what

    out = []
    for key in (*now, *(k for k in was if k not in now)):
        if was.get(key) == now.get(key):
            continue
        name, what = say(key)
        if key not in was:
            out.append(f"{name}: {what}, new" if what.startswith(("goes", "masked")) else f"{name}: {what} {show(now[key])}, new")
        elif key not in now:
            out.append(f"{name}: {what}, gone")
        else:
            out.append(f"{name}: {what} {show(was[key])} → {show(now[key])}")
    return out


def stale_tests(old: Design, new: Design) -> dict[str, list[str]]:
    was, now = needed_tests(old), needed_tests(new)
    return {k: _because(new, old, was[k], f) for k, f in now.items() if k in was and k in old.tests and was[k] != f}


def judge_tests(old: Design, new: Design, results: list) -> list[dict]:
    was, stale, out = needed_tests(old), stale_tests(old, new), []
    for kind, facts in needed_tests(new).items():
        t = {"kind": kind, **TESTS[kind], "facts": facts, "because": [], "score": None}
        fresh = [x["score"] for x in results if x["kind"] == kind and x["facts"] == facts]
        if fresh:
            t["score"], t["fresh"] = fresh[-1], True
        elif kind in old.tests and was.get(kind) == facts:
            t["score"] = old.tests[kind]
        else:
            t["because"] = stale.get(kind, [])
            t["last"] = old.tests.get(kind) if kind in was else None
        if t["score"] is None:
            t["state"] = "stale" if t["because"] else "never"
        else:
            t["state"] = "ok" if t["score"] >= t["pass"] else "failed"
        out.append(t)
    return out


def repeat_hours(old, new, results) -> float:
    return sum(t["hours"] for t in judge_tests(old, new, results) if t["state"] != "ok")


def fingerprint(d: Design, limits: dict) -> str:
    rules = {k: v for k, v in limits.items() if k != "weeks"}  # the weeks change a cost, not a verdict
    return hashlib.sha256(json.dumps([covered(d), rules], sort_keys=True).encode()).hexdigest()[:12]


def covered(d: Design) -> dict[str, str]:
    """The facts that a standard or a test reads. Owner, names, notes, copies running and runs a week are left out."""
    out = {"off switch": str(d.off_switch)}
    for k, p in d.parts.items():
        for f, v in p.model_dump(exclude={"name", "about", "replicas", "per_week"}, exclude_none=True).items():
            if v != []:
                out[f"{k}.{f}"] = f"{v:g}" if isinstance(v, float) else ", ".join(v) if isinstance(v, list) else str(v)
    out |= {f"{f.src} > {f.dst}": ", ".join(f.marks) or "open" for f in d.flows}
    return out


class Trials:
    """Applies sets of changes to the approved version and remembers what each set breaks."""

    def __init__(self, old, new, limits):
        self.old, self.new, self.limits = old, new, limits
        self.changes = diff(old, new)
        self.ids = [c.id for c in self.changes]
        self.memo = {}

    def broken(self, ids) -> frozenset:
        ids = frozenset(ids)
        if ids not in self.memo:
            self.memo[ids] = keys(apply(self.old, self.new, ids, self.changes), self.limits)
        return self.memo[ids]

    def causes(self, key) -> list[str]:
        """The smallest set of changes that alone breaks this standard here. Singles and pairs are all tried;
        beyond that, changes are dropped one by one for as long as it stays broken."""
        for n in (1, 2) if len(self.ids) <= MAX_PAIRS else (1,):
            for combo in combinations(self.ids, n):
                if key in self.broken(combo):
                    return list(combo)
        left = list(self.ids)
        for c in self.ids:
            rest = [x for x in left if x != c]
            if key in self.broken(rest):
                left = rest
        return left

    def hold_back(self) -> list[list[str]]:
        """All smallest sets of changes that, left out, leave nothing broken."""
        if self.broken([]):
            return []
        top = 3 if len(self.ids) <= MAX_PAIRS else 1
        for n in range(1, min(top, len(self.ids)) + 1):
            sets = [list(c) for c in combinations(self.ids, n) if not self.broken(set(self.ids) - set(c))]
            if sets:
                return sets
        kept = []
        for c in self.ids:
            if not self.broken([*kept, c]):
                kept.append(c)
        return [[c for c in self.ids if c not in kept]]


def check(old: Design, new: Design, limits: dict, results: list) -> dict:
    new = clone(new)
    new.tests = {}
    trials = Trials(old, new, limits)
    texts = {c.id: c.text for c in trials.changes}
    before = trials.broken([])
    found = []
    for f in findings(new, limits):
        key = (f.standard, f.part)
        already = key in before
        found.append({"standard": f.standard, "part": f.part, "title": STANDARDS[f.standard]["title"],
                      "reading": STANDARDS[f.standard]["reading"], "why": f.why, "paths": f.paths, "already": already,
                      "causes": [] if already else trials.causes(key)})
    tests = judge_tests(old, new, results)
    options, exact = [], True
    if found:
        fixes, exact = repairs(old, new, limits, results)
        options = [{"kind": "repair", "hours": x["hours"], "design": dump(x["design"]), "held": [],
                    "patches": [{"pattern": p.pattern, "text": p.text, "build": p.cost(limits)[0],
                                 "people": round(p.cost(limits)[1], 1), "per_week": p.per_week} for p in x["patches"]]}
                   for x in fixes]
        sets = trials.hold_back()
        if sets:
            tried = []
            for s in sets[:30]:
                d = apply(old, new, set(trials.ids) - set(s), trials.changes)
                d.tests = {}
                tried.append((repeat_hours(old, d, results), s, d))
            hours, held, d = min(tried, key=lambda x: x[0])
            options.append({"kind": "hold", "patches": [], "design": dump(d), "held": [texts[c] for c in held],
                            "others": len(sets) - 1, "all_held": len(held) == len(trials.ids),
                            "hours": {"build": 0, "people": 0, "tests": hours, "total": hours}})
    open_tests = [t for t in tests if t["state"] != "ok"]
    return {
        "system": new.system, "owner": new.owner,
        "verdict": "stop" if found else "retest" if open_tests else "holds",
        "changes": [{"id": c.id, "text": c.text} for c in trials.changes],
        "findings": found, "tests": tests, "options": options, "exact": exact,
        "test_hours": {"repeat": sum(t["hours"] for t in open_tests), "all": sum(t["hours"] for t in tests)},
        "volumes": [{"part": k, "name": new.called(k), "per_week": p.per_week} for k, p in new.parts.items()
                    if any(f["part"] == k and f["standard"] in PERSON_HELPS for f in found) and p.per_week is not None],
        "fingerprint": fingerprint(new, limits), "same_facts": fingerprint(new, limits) == fingerprint(old, limits),
    }


def approve(old: Design, new: Design, limits: dict, results: list) -> tuple[list[str], dict | None]:
    r = check(old, new, limits, results)
    reasons = [f"Standard broken: {f['title']}." for f in r["findings"]]
    state = {"stale": "must be repeated", "never": "has never run", "failed": "is below its pass mark"}
    reasons += [f"{t['name']} {state[t['state']]}." for t in r["tests"] if t["state"] != "ok"]
    if reasons:
        return reasons, None
    signed = clone(new)
    signed.tests = {t["kind"]: t["score"] for t in r["tests"]}
    return [], {"system": new.system, "fingerprint": r["fingerprint"], "covers": covered(new), "limits": limits,
                "tests": [{k: t[k] for k in ("kind", "name", "score", "pass")} for t in r["tests"]],
                "approved_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), "design": dump(signed)}
