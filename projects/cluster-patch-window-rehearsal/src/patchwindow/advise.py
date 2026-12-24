"""Decide which nodes may be patched tonight, what holds the others, and which change would free them.

Every change that is offered has been applied to a copy of the cluster and rehearsed first.
"""

import math
import re
import time
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator

from . import runbook
from .cluster import DumpError, Site
from .drain import OpError, Settings, Sim

PLACEMENTS = 12
TRIAL_PLACEMENTS = 4
PLACEMENT_SECONDS = 2.5  # after this no further placement is tried
BUDGET_SECONDS = 6.0  # after this no further change is tried
HARD_SECONDS = 20.0  # after this the visitor gets a sentence instead of an answer
Key = Annotated[str, Field(max_length=520)]


class Op(BaseModel):
    op: Literal["scale", "budget", "new_budget", "repair", "delete_pod", "agree", "order"]
    id: Key | None = None
    name: Key | None = None
    pod: Key | None = None
    node: Key | None = None
    before: Key | None = None
    to: int | None = Field(None, ge=0, le=50)
    max_unavailable: int | None = Field(None, ge=1, le=50)
    min_available: int | None = Field(None, ge=1, le=50)
    minutes: float | None = Field(None, ge=0, le=1440)

    def model_post_init(self, _):
        need = {"scale": ("id", "to"), "budget": ("name", "max_unavailable"), "new_budget": ("id", "min_available"),
                "repair": ("pod",), "delete_pod": ("pod",), "agree": ("id", "minutes"), "order": ("node", "before")}[self.op]
        if any(getattr(self, k) is None for k in need):
            raise ValueError(f"{self.op} needs {' and '.join(need)}")


class Event(BaseModel):
    node: Key
    event: Literal["back", "lost", "returned"]
    at: float | None = Field(None, ge=0, le=2880)


class Request(BaseModel):
    start: str = "01:00"
    end: str = "04:00"
    patch_min: float = Field(12, ge=1, le=240)
    reserve_min: float = Field(30, ge=0, le=600)
    timeout_min: float = Field(10, ge=1, le=120)
    order: list[Key] = Field([], max_length=60)
    agreed: dict[Key, Annotated[float, Field(ge=0, le=1440)]] = Field({}, max_length=1500)
    default_agreed: float = Field(0, ge=0, le=1440)
    ops: list[Op] = Field([], max_length=60)
    progress: list[Event] = Field([], max_length=120)

    @field_validator("start", "end")
    @classmethod
    def _time(cls, v):
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
            raise ValueError("write the time as HH:MM, for example 01:00")
        return v

    @property
    def length(self):
        """Window length in minutes; an end before the start is the next day."""
        a, b = (int(t[:2]) * 60 + int(t[3:]) for t in (self.start, self.end))
        return (b - a) % 1440 or 1440


def short(key):
    return key.split("/")[-1]


def minutes(seconds):
    m = seconds / 60
    return f"{round(seconds)} s" if seconds < 60 else f"{m:.0f} min" if abs(m - round(m)) < 0.05 else f"{m:.1f} min"


def listed(names):
    names = list(names)
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else ""


class Case:
    """One cluster, one window and one set of changes."""

    def __init__(self, site, req, ops, deadline):
        self.site, self.req, self.ops, self.deadline = site, req, ops, deadline
        self.hard = deadline + HARD_SECONDS
        self.agreed = dict(req.agreed)
        self.order = self._order(ops)
        self.limit = (req.length - req.reserve_min) * 60
        for o in ops:
            if o["op"] == "agree":
                if o["id"] not in site.workloads:
                    raise OpError(f"There is no workload {o['id']} in this cluster.")
                self.agreed[o["id"]] = o["minutes"]
        self.bases = {}
        self.touched = [e.node for e in req.progress]
        self.lost = [e.node for i, e in enumerate(req.progress) if e.event == "lost"
                     and not any(l.node == e.node and l.event == "returned" for l in req.progress[i:])]
        self.remaining = [n for n in self.order if n not in self.touched]

    def _order(self, ops):
        site = self.site
        able = [n for n in site.nodes if site.ready_node(n)]
        unknown = [n for n in self.req.order if n not in site.nodes]
        if unknown:
            raise OpError(f"There is no node {unknown[0]} in this cluster.")
        plane = "node-role.kubernetes.io/control-plane"
        rest = sorted(able, key=lambda n: (plane not in (site.nodes[n]["metadata"].get("labels") or {}), n))
        order = list(dict.fromkeys([n for n in self.req.order if n in able] or rest))
        for o in ops:
            if o["op"] == "order":
                if o["node"] not in order or o["before"] not in order or o["node"] == o["before"]:
                    raise OpError(f"{o['node']} cannot be moved before {o['before']}: both must be in the plan.")
                order.remove(o["node"])
                order.insert(order.index(o["before"]), o["node"])
        return order

    def allowed(self, key):
        return self.agreed.get(key, self.req.default_agreed) * 60

    def base(self, variant, keep_log=False):
        """The cluster after the changes and everything that has happened in the window so far."""
        if (variant, keep_log) not in self.bases:
            sim = Sim(self.site, Settings(self.req.patch_min, self.req.timeout_min), variant, keep_log)
            sim.apply([o for o in self.ops if o["op"] not in ("agree", "order")])
            self.bases[variant, keep_log] = sim, self._replay(sim)
        sim, steps = self.bases[variant, keep_log]
        return sim.clone(), list(steps)

    def _replay(self, sim):
        steps, gone, done = [], set(), set()
        for e in self.req.progress:
            at = None if e.at is None else e.at * 60
            if e.node not in self.order:
                raise OpError(f"{e.node} is not in this window's plan.")
            if e.event == "returned":
                if e.node not in gone:
                    raise OpError(f"{e.node} was not reported lost, so it cannot return.")
                if at is None or (at < sim.t and not sim.variant):
                    raise OpError(f"{e.node} cannot return before {self.clock(sim.t)}, the last thing reported.")
                gone.discard(e.node)
                step = sim.returned(e.node, at)
            else:
                if e.node in done:
                    raise OpError(f"{e.node} is reported twice.")
                done.add(e.node)
                if e.event == "lost":
                    gone.add(e.node)
                step = sim.step(e.node, back_at=at if e.event == "back" else None,
                                lost_at=(at if at is not None else sim.t + 3600) if e.event == "lost" else None)
                if step.state not in ("patched", "lost"):
                    raise OpError(f"{e.node} cannot have been drained as this cluster stands. Apply the change it needs first, "
                                  "or load a fresh dump.")
                if at is not None and at < step.drained and not sim.variant:
                    raise OpError(f"{e.node} is drained at {self.clock(step.drained)} at the earliest, so {self.clock(at)} is too soon.")
            step.problems = []
            step.done = e.event
            steps.append(step)
        return steps

    def clock(self, t):
        total = int(self.req.start[:2]) * 60 + int(self.req.start[3:]) + t / 60
        return f"{int(total // 60) % 24:02d}:{int(total % 60):02d}"

    def judge(self, sim, step):
        kept = []
        for p in step.problems:
            if p["kind"] == "down":
                total = sim.down(p["object"])
                if total <= self.allowed(p["object"]):
                    continue
                p = {**p, "seconds": round(total)}
            kept.append(p)
        if sim.t > self.limit and step.state == "patched":
            kept.append({"kind": "late", "object": step.node, "seconds": round(sim.t - self.limit)})
        return kept

    def run(self, scope, variant, careful, keep_log=False):
        """Play the remaining nodes. `careful` rewinds and leaves out a node that breaks a rule."""
        sim, steps = self.base(variant, keep_log)
        held = {}
        for n in scope:
            if time.monotonic() > self.hard:
                raise DumpError("This cluster is too large for the small machine this demo runs on. Run it locally with "
                                "python -m patchwindow, or rehearse fewer nodes.")
            before = sim.clone() if careful else None
            step = sim.step(n)
            step.problems = self.judge(sim, step)
            if step.problems and careful:
                held[n] = step.problems
                sim = before
                continue
            steps.append(step)
        return sim, steps, held

    def states(self, nodes):
        """The cluster just before each of these nodes, with the nodes that break a rule left out so far."""
        sim, out = self.base(0)[0], {}
        for n in self.remaining:
            before = sim.clone()
            if n in nodes:
                out[n] = before
                if len(out) == len(nodes):
                    break
            step = sim.step(n)
            if self.judge(sim, step):
                sim = before.clone()
        return out

    def out_of_time(self):
        return time.monotonic() > self.deadline

    def problems(self, placements):
        """{(kind, object): problem} over all placements, as the window would go if it started now, and the longest pauses."""
        found, tried, down = {}, 0, {}
        for v in range(placements):
            if v and self.out_of_time():
                break
            tried += 1
            seen = set()
            sim, steps, _ = self.run(self.remaining, v, False)
            for k in sim.series:
                down[k] = max(down.get(k, 0), sim.down(k))
            for s in steps:
                for p in s.problems:
                    key = p["kind"], p["object"]
                    g = found.setdefault(key, {**p, "nodes": [], "seen": 0})
                    if s.node not in g["nodes"]:
                        g["nodes"].append(s.node)
                    if p.get("seconds", 0) > g.get("seconds", 0):
                        g["seconds"] = p["seconds"]
                    if key not in seen:
                        seen.add(key)
                        g["seen"] += 1
        return found, tried, down

    def safe(self, placements):
        """The nodes that pass in every placement tried, and why each other node is left out."""
        scope, out = list(self.remaining), {}
        while True:
            failed, tried, worst, down = {}, 0, {}, {}
            for v in range(placements):
                if v and self.out_of_time():
                    break
                tried += 1
                sim, steps, held = self.run(scope, v, True)
                for n, why in held.items():
                    failed.setdefault(n, why)
                for s in steps:
                    worst[s.node] = max(worst.get(s.node, 0), s.settled - s.start)
                for k in sim.series:
                    down[k] = max(down.get(k, 0), sim.down(k))
            out |= failed
            if not failed:
                return scope, out, tried, worst, down
            scope = [n for n in scope if n not in failed]


def _waiting(site, key):
    for c in site.raw_pods[key]["status"].get("containerStatuses", []):
        reason = c.get("state", {}).get("waiting", {}).get("reason")
        if reason:
            return f"{reason}, {c['restartCount']} restarts"
    return "not Ready"


def _sick(case, p):
    """Pods of the original dump that were broken already and use up the budget."""
    return [w["pod"] for w in p["waiting"] if w["broken"] and w["pod"] in case.site.raw_pods]


def _budget_story(case, sim, p):
    spec, status, sick = sim.budgets[p["object"]], p["status"], _sick(case, p)
    stranded = [w for w in p["waiting"] if not w["broken"] and w["state"] == "pending"]
    pinned = [w for w in stranded if "PersistentVolume" in w["message"] or w["pod"] in case.site.raw_pods]
    text = f"The budget ({_rule(spec)}) needs {status[1]} healthy and there {'is' if status[2] == 1 else 'are'} {status[2]}. "
    if sick:
        return text + f"{listed(f'{short(k)} ({_waiting(case.site, k)})' for k in sick)} already uses up the one that may be " \
                      "missing, so no healthy copy may leave."
    if case.lost and pinned:
        return text + f"{listed(short(w['pod']) for w in pinned)} cannot run until {listed(case.lost)} is back, " \
                      "so no other copy may leave."
    if stranded:
        return text + f"A copy that already left has nowhere to start. {stranded[0]['message']}"
    return text + f"Every eviction is refused, and the drain waits out its {case.req.timeout_min:g} min timeout."


def _explain(case, sim, p):
    kind, name = p["kind"], short(p["object"])
    if kind == "budget":
        return _budget_story(case, sim, p)
    if kind == "two_budgets":
        return f"{listed(short(b) for b in p['budgets'])} both match this pod. The eviction API refuses it until only one does."
    if kind == "bare_pod":
        return "kubectl drain refuses the whole node before it evicts anything, because nothing would recreate this pod."
    if kind == "slow_stop":
        return f"{name} may take up to {minutes(p['seconds'])} to shut down, and the drain gives up after {case.req.timeout_min:g} min. " \
               "Set a longer drain timeout."
    if kind == "quorum":
        return f"etcd has {p['members']} members and needs {p['need']}. Without this node only {p['well']} would be well, " \
               "and the API would stop."
    if kind == "stuck":
        return f"{p['have']} of {p['want']} copies come back after the node returns. {p['message']}".strip()
    if kind == "late":
        return f"It would be finished {minutes(p['seconds'])} after {case.clock(case.limit)}, inside the " \
               f"{case.req.reserve_min:g} min kept free for getting a node back."
    agreed = f"{case.allowed(p['object']) / 60:g} min agreed"
    text = f"No copy of {name} runs for {minutes(p['seconds'])}, with {agreed}. "
    if p["cause"] == "no_room":
        return text + f"Its replacement has nowhere to go until the node is back. {p['message']}"
    if p["cause"] == "pinned":
        return text + "Its volume lives on this node, so it waits for the reboot."
    if p["cause"] == "same_node":
        return text + "All its copies sit on one node and no budget makes them leave one at a time."
    return text + "It has one copy, and each move is a restart."


def _candidates(case, sim, p):
    """Changes worth trying for one problem, as (label, ops, what a person must check)."""
    site, out = case.site, []
    kind, key = p["kind"], p["object"]

    def twice(owner, extra=()):
        n = sim.replicas[owner] + 1
        out.append((f"Run {n} copies of {short(owner)} for the window", [{"op": "scale", "id": owner, "to": n}, *extra],
                    f"Only if {n} copies may run at the same time."))

    if kind == "budget":
        sick = _sick(case, p)
        owner = sim.pods[p["pods"][0]].owner
        if sick:
            out.append((f"Get {listed(short(n) for n in sick)} Ready before the window", [{"op": "repair", "pod": n} for n in sick],
                        "This is work for a person. The rehearsal treats it as done."))
        if site.workloads[owner].kind == "Deployment":
            twice(owner)
        if not sick:
            out.append((f"Let {short(owner)} restart", [{"op": "budget", "name": key, "max_unavailable": 1}],
                        "The service pauses. Ask the control room first."))
    elif kind == "bare_pod":
        out.append((f"Delete {listed(short(n) for n in p['pods'])} before the window",
                    [{"op": "delete_pod", "pod": n} for n in p["pods"]], "Nothing recreates it. Ask who uses it."))
    elif kind in ("down", "stuck"):
        deployment = site.workloads[key].kind == "Deployment"
        if p.get("cause") == "same_node":
            out.append((f"Add a budget for {short(key)}", [{"op": "new_budget", "id": key, "min_available": 1}],
                        "The copies then leave one at a time."))
        if kind == "stuck" or p.get("cause") == "no_room":
            for k, w in site.workloads.items():
                if w.kind in ("Deployment", "StatefulSet") and k != key and sim.replicas[k] and case.allowed(k) >= case.req.length * 60:
                    out.append((f"Stop {short(k)} for the window", [{"op": "scale", "id": k, "to": 0}],
                                f"{short(k)} is off from start to end."))
        if deployment and p.get("cause") in ("single", "no_room"):
            twice(key, [{"op": "new_budget", "id": key, "min_available": 1}])
        if kind == "down":
            need = math.ceil(p["seconds"] / 60)
            out.append((f"Agree {need} min for {short(key)}", [{"op": "agree", "id": key, "minutes": need}],
                        "Ask the control room first."))
    return out[:6]


def _moves(case, nodes):
    for n in nodes:
        for other in case.remaining[:case.remaining.index(n)][::-1]:
            yield {"op": "order", "node": n, "before": other}


def _try(case, target, known, label, ops, check):
    """Rehearse one candidate. Returns ("fix" or "tried", entry)."""
    def outcome(extra):
        c = Case(case.site, case.req, case.ops + extra, case.deadline)
        waiting = [p for p in c.base(0)[0].pods.values() if p.state == "pending" and not p.held]
        return c, c.problems(TRIAL_PLACEMENTS)[0], waiting

    trial, found, waiting = outcome(ops)
    if waiting:
        return "tried", {"label": label, "why": f"No room for {short(waiting[0].owner)}. {waiting[0].message}"}
    new = [k for k in found if k not in known]
    if target[0] == "budget" and target not in found and new and all(k[0] == "down" for k in new):
        need = [(k[1], math.ceil(found[k]["seconds"] / 60)) for k in new]
        ops = ops + [{"op": "agree", "id": k, "minutes": n} for k, n in need]
        label += f", with {listed(f'{n} min' for _, n in need)} agreed"
        trial, found, _ = outcome(ops)
        new = [k for k in found if k not in known]
    if target in found and target[0] == "down" and found[target]["seconds"] < known[target]["seconds"]:
        for move in _moves(trial, found[target]["nodes"]):
            if trial.out_of_time():
                break
            c, after, _ = outcome([*ops, move])
            if target not in after and not [k for k in after if k not in known]:
                ops, trial, found, new = [*ops, move], c, after, []
                label += f" and drain {move['node']} before {move['before']}"
                break
    if target in found:
        left = found[target]
        why = f"Still down for {minutes(left['seconds'])}." if target[0] == "down" else "The node is still held."
        return "tried", {"label": label, "why": why}
    new = [k for k in new if k[0] != "late"]
    # Repairing or deleting a pod breaks nothing itself: a new problem was hidden behind the old one.
    causes = any(o["op"] in ("scale", "budget", "new_budget") for o in ops)
    if causes and any(set(found[k]["nodes"]) & set(known[target]["nodes"]) for k in new):
        return "tried", {"label": label, "why": f"It then breaks {listed(short(k[1]) for k in new)}."}
    scope, out = trial.safe(TRIAL_PLACEMENTS)[:2]
    still = [(n, sorted({short(q["object"]) for q in out[n] if q["kind"] != "late"})) for n in known[target]["nodes"] if n in out]
    return "fix", {"label": label, "ops": ops, "check": check, "commands": runbook.commands(case.site, ops)[0],
                   "then": f"{len(scope)} of {len(trial.remaining)} nodes are then safe."
                   + "".join(f" {n} is still held by {listed(by)}." for n, by in still if by and not new)
                   + (f" It uncovers the next problem: {listed(short(k[1]) for k in new)}." if new else "")}


def _fixes(case, sim, p, known):
    """What helps, what does not, and whether time ran out before every change was tried."""
    fixes, tried = [], []
    for label, ops, check in _candidates(case, sim, p):
        if case.out_of_time():
            return fixes, tried, True
        try:
            kind, entry = _try(case, (p["kind"], p["object"]), known, label, ops, check)
        except OpError as e:
            kind, entry = "tried", {"label": label, "why": str(e)}
        (fixes if kind == "fix" else tried).append(entry)
    return fixes, tried, False


def _verdict(case, scope, left_out, end, first):
    total, n = len(case.remaining), len(scope)
    if case.req.progress and not total:
        return {"level": "go", "headline": f"Window finished at {case.clock(end)}.",
                "detail": f"{listed(case.lost)} is still down." if case.lost else "Every node in the plan is patched."}
    spare = f"The last one is done by {case.clock(end)}, {minutes(max(0, case.limit - end))} before the latest finish at {case.clock(case.limit)}."
    lost = f"{listed(case.lost)} is lost. " if case.lost else ""
    if n == total:
        return {"level": "go", "headline": f"{lost}Go. {'All' if n > 1 else 'The'} {n} {'remaining ' if case.req.progress else ''}"
                                           f"node{'s fit' if n > 1 else ' fits'} the window.",
                "detail": spare}
    if not n:
        return {"level": "stop", "headline": f"{lost}{'Stop here' if case.req.progress else 'No go'}. No {'other ' if case.lost else ''}"
                                             "node can be patched safely tonight.",
                "detail": first or ""}
    if case.req.progress:
        return {"level": "part", "headline": f"{lost}Leave {listed(left_out)} alone. {listed(scope)} can still go.", "detail": spare}
    return {"level": "part", "headline": f"Not as it stands. {n} of {total} nodes are safe tonight.",
            "detail": f"{first} The safe part alone is done by {case.clock(end)}."}


def _segments(series, opened, end):
    out = []
    for (t, n), (stop, _) in zip(series, [*series[1:], (end, 0)], strict=True):
        state = "down" if n == 0 and opened else "low" if n < opened else "full"
        if stop <= t:
            continue
        if out and out[-1]["state"] == state:
            out[-1]["to"] = stop
        else:
            out.append({"from": t, "to": stop, "state": state})
    return [s for s in out if s["state"] != "full"]


def _step(case, s, limit_start=None):
    first = next((p for p in s.problems), None)
    return {"node": s.node, "start": s.start, "drained": s.drained, "back": s.back, "settled": s.settled, "done": getattr(s, "done", None),
            "state": s.state if s.state != "patched" else ("late" if first and first["kind"] == "late" else "breach" if first else "patched"),
            "latest": limit_start, "log": [{**e, "at": case.clock(e["t"])} for e in s.log]}


def rehearse(objects, req):
    try:
        return _rehearse(objects, req)
    except (KeyError, TypeError, AttributeError, ValueError, IndexError) as e:
        if isinstance(e, DumpError | OpError):
            raise
        raise DumpError(f"The dump has a field of the wrong shape ({type(e).__name__}).") from None


def _rehearse(objects, req):
    site = Site(objects)
    case = Case(site, req, [o.model_dump(exclude_none=True) for o in req.ops], time.monotonic() + PLACEMENT_SECONDS)
    if not case.order:
        raise DumpError("No node in this dump is Ready, so there is nothing to rehearse.")
    sim, steps, _ = case.run(case.remaining, 0, False, keep_log=True)
    scope, _, tried, worst, down = case.safe(PLACEMENTS)
    known, seen, as_is = case.problems(PLACEMENTS)
    left_out = [n for n in case.remaining if n not in scope]
    case.deadline += BUDGET_SECONDS - PLACEMENT_SECONDS
    plan_sim, plan, _ = case.run(scope, 0, False, keep_log=True)

    # The state each story refers to: the cluster just before the first node with that problem.
    problems, states = [], case.states({p["nodes"][0] for p in known.values()})
    for (kind, key), p in known.items():
        state = states[p["nodes"][0]]
        if kind == "budget":
            p["pods"] = [x for x in p["pods"] if x in state.pods]
            if not p["pods"]:
                p["pods"] = [next(x.key for x in state.pods.values() if x.owner and site_match(state, key, x))]
        fixes, no_help, untried = ([], [], False) if req.progress else _fixes(case, state, p, known)
        problems.append({"kind": kind, "object": key, "nodes": p["nodes"], "seconds": p.get("seconds"),
                         "why": _explain(case, state, p), "refusal": _refusal(p), "fixes": fixes, "tried": no_help, "untried": untried,
                         "seen": p["seen"], "of": seen})
    problems.sort(key=lambda p: (p["kind"] == "late", case.remaining.index(p["nodes"][0])))
    first = _first_stop(case, steps)
    end = max((s.settled for s in plan), default=plan_sim.t)
    now = plan[-len(scope)].start if scope else plan_sim.t
    end = max(end, now + sum(worst[n] for n in scope))
    services = []
    for k, series in sorted(sim.series.items(), key=lambda kv: kv[0]):
        budget = next((b for b in sim.budgets if site_match_any(sim, b, k)), None)
        services.append({"id": k, "kind": site.workloads[k].kind, "copies": sim.replicas[k], "ready": sim.opened[k],
                         "budget": _rule(sim.budgets[budget]) if budget else None, "lowest": min(n for _, n in series),
                         "down": sim.down(k), "worst": as_is[k], "agreed": case.allowed(k) / 60,
                         "plan_down": down.get(k, 0), "segments": _segments(series, sim.opened[k], sim.t),
                         "stopped": sim.replicas[k] == 0})
    result = {
        "verdict": _verdict(case, scope, left_out, end, first),
        "order": case.order, "safe": scope, "held": left_out, "lost": case.lost,
        "steps": [_step(case, s, case.limit - worst[s.node] if s.node in scope else None) for s in steps],
        "plan": [_step(case, s, case.limit - worst[s.node] if s.node in scope else None) for s in plan],
        "problems": problems, "services": services, "notes": site.notes(),
        "limit": case.limit, "length": req.length * 60, "end": end, "now": now,
        "placements": tried,
        "changes": [{"ops": [o], "label": runbook.describe(o), "commands": runbook.commands(site, [o])[0]} for o in case.ops],
    }
    result["runbook"] = runbook.write(case, result, plan_sim)
    result["notice"] = runbook.notice(case, result, plan_sim)
    return result


def site_match(sim, budget, pod):
    return budget in sim.budget_status(only=pod)


def site_match_any(sim, budget, owner):
    pod = next((p for p in sim.pods.values() if p.owner == owner), None)
    return pod is not None and site_match(sim, budget, pod)


def _rule(spec):
    key = "minAvailable" if "minAvailable" in spec else "maxUnavailable"
    return f"{key} {spec.get(key, 0)}"


def _refusal(p):
    if p["kind"] == "budget":
        ns, name = p["pods"][0].split("/")
        return f'error when evicting pods/"{name}" -n "{ns}" (will retry after 5s): Cannot evict pod as it would violate the ' \
               "pod's disruption budget."
    if p["kind"] == "two_budgets":
        ns, name = p["object"].split("/")
        return f'error when evicting pods/"{name}" -n "{ns}": This pod has more than one PodDisruptionBudget, which the eviction ' \
               "subresource does not support."
    if p["kind"] == "bare_pod":
        return f"cannot delete Pods that declare no controller (use --force to override): {', '.join(p['pods'])}"
    return p.get("message") or None


def _first_stop(case, steps):
    for s in steps:
        for p in s.problems:
            if p["kind"] in ("budget", "two_budgets"):
                return f"Start it now and the drain of {s.node} hangs at {case.clock(s.start)} on {short(p['object'])}."
            if p["kind"] == "bare_pod":
                return f"Start it now and kubectl refuses to drain {s.node} at {case.clock(s.start)}."
            if p["kind"] == "slow_stop":
                return f"The drain of {s.node} at {case.clock(s.start)} runs out of time on {short(p['object'])}."
            if p["kind"] == "quorum":
                return f"{s.node} would take etcd below its majority."
            if p["kind"] == "late":
                return f"{s.node} would finish after {case.clock(case.limit)}."
            return f"Draining {s.node} at {case.clock(s.start)} takes {short(p['object'])} below what was agreed."
    return ""
