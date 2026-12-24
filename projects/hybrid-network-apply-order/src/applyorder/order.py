"""Finds the order that costs the least downtime, exactly, by searching every reachable state."""

from dataclasses import dataclass, field
from heapq import heappop, heappush

from .plan import InputError

MAX_STATES = 40000


@dataclass
class Moment:
    """One step of an order: the flows down while it runs, and after it."""

    id: str
    minutes: float
    during: list  # half state, only for a replace
    after: list
    counted: list  # flows down for the length of this step and the wait before it
    needs: str = ""


@dataclass
class Order:
    ids: list
    moments: list
    down: dict
    final: list
    broken: list = field(default_factory=list)

    @property
    def minutes(self):
        return sum(m.minutes for m in self.moments)


def _halves(m, mask, bit):
    return m.states((mask, bit)) if m.changes[bit].action == "replace" else []


def _cost(m, known, mask, bit):
    """Minutes each flow is down because of one step. A flow that is down when the step starts has
    also been down for the wait since the last one."""
    step = m.changes[bit].minutes
    now = m.states((mask, -1))
    half = _halves(m, mask, bit)
    out = []
    for n, flow in enumerate(m.flows):
        if flow.name in known:
            out.append(0)
        elif not now[n].up:
            out.append(m.gap + step)
        elif half and not half[n].up:
            out.append(step)
        else:
            out.append(0)
    return out


def always_down(m):
    """Flows that do not work before or after are reported, but no order can help them."""
    return {f.name for f, a, b in zip(m.flows, m.states(m.start), m.states(m.end), strict=True) if not a.up and not b.up}


def _sort_out(m):
    """Steps that touch traffic are searched. The others go first if they prepare, last if they clean up."""
    core = m.core
    n = len(m.changes)
    above = m.before_mask
    below = [sum(1 << j for j in range(n) if above[j] >> i & 1) for i in range(n)]
    last = 0
    for i in range(n):
        if not core >> i & 1 and not below[i] & core and (above[i] & core or m.changes[i].action == "delete"):
            last |= 1 << i | below[i]
    first = 0
    for i in range(n):
        if not (core | last) >> i & 1:
            if above[i] & core:
                core |= 1 << i
            else:
                first |= 1 << i
    return first, core, last


def _line_up(m, bits, done):
    """Any legal order: stay in one workspace while possible, and leave steps with no way back until last."""
    out, where = [], None
    left = [i for i in range(len(m.changes)) if bits >> i & 1]
    while left:
        ready = [i for i in left if m.before_mask[i] & ~done == 0]
        i = min(ready, key=lambda i: (bool(m.changes[i].no_way_back), m.changes[i].workspace != where, i))
        left.remove(i)
        out.append(i)
        done |= 1 << i
        where = m.changes[i].workspace
    return out


def solve(m, done=0, one_at_a_time=False):
    """The best order. With `one_at_a_time`, the best that finishes each workspace before the next and
    leaves the hand work until last, which is how such a change is usually run."""
    rank = {name: n for n, name in enumerate([*m.plans, "site"])}
    known = always_down(m)
    first, core, last = _sort_out(m)
    lead = _line_up(m, first & ~done, done)
    start = done | first
    goal = start | core
    bits = [i for i in range(len(m.changes)) if (core & ~done) >> i & 1]
    start_sig, end_sig = _paths(m, m.start), _paths(m, m.end)

    def settled(mask):
        sig = _paths(m, (mask, -1))
        return sig in (start_sig, end_sig)

    # Cost, in order of weight: minutes for flows that allow none, all minutes, steps taken while a
    # bypass is on or some traffic has moved and some has not, steps after one with no way back or after a removal, changes of workspace.
    heap = [((0, 0, 0, 0, 0), start, "", None)]
    came, best = {}, {}
    while heap:
        cost, mask, where, prev = heappop(heap)
        if (mask, where) in came:
            continue
        came[mask, where] = prev
        if mask == goal:
            path = []
            key = (mask, where)
            while came[key] is not None:
                i, key = came[key]
                path.append(i)
            order = lead + path[::-1]
            return _with_twins(m, [m.changes[i].id for i in order + _line_up(m, last & ~done, goal)], done)
        m.in_time()
        if len(came) > MAX_STATES:
            raise InputError("Too many steps move traffic for an exact answer. Split the work into two changes and run them one after the other.")
        mixed = m.exposed(mask) or not settled(mask)
        passed = any(m.changes[i].no_way_back for i in range(len(m.changes)) if (mask & ~done) >> i & 1)
        ready = [i for i in bits if not mask >> i & 1 and not m.before_mask[i] & ~mask]
        if one_at_a_time and ready:
            turn = min(rank[m.changes[i].workspace] for i in ready)
            ready = [i for i in ready if rank[m.changes[i].workspace] == turn]
        for i in ready:
            nxt, ws = mask | 1 << i, m.changes[i].workspace
            down = _cost(m, known, mask, i)
            strict = sum(d for d, f in zip(down, m.flows, strict=True) if not f.allowed)
            early = (goal & ~nxt).bit_count() if m.changes[i].action == "delete" else 0
            new = (cost[0] + strict, cost[1] + sum(down), cost[2] + mixed, cost[3] + passed + early, cost[4] + (ws != where and where != ""))
            if (nxt, ws) not in came and new < best.get((nxt, ws), (float("inf"),)):
                best[nxt, ws] = new
                heappush(heap, (new, nxt, ws, (i, (mask, where))))
    raise InputError("No order satisfies what the plans need first.")


def _with_twins(m, ids, done):
    """Moves each step nobody listed traffic for to right after the ones it belongs with, or as soon after as costs nothing."""
    best = score(m, ids, done)
    for bit, others in reversed(m.twins.items()):
        name = m.changes[bit].id
        if name not in best.ids:
            continue
        rest = [i for i in best.ids if i != name]
        first = max((n + 1 for n, i in enumerate(rest) if m.bit[i] in others), default=0)
        for at in range(first, len(rest) + 1):
            trial = score(m, [*rest[:at], name, *rest[at:]], done)
            if not trial.broken and trial.down == best.down:
                best = trial
                break
    return best


def _paths(m, state):
    return tuple(t.signature for t in m.states(state))


def score(m, ids, done=0):
    """Minutes down for each flow in a given order, checking that Terraform could follow it."""
    unknown = [i for i in ids if i not in m.bit]
    if unknown or len(set(ids)) != len(ids):
        raise InputError("The order names a step twice, or one that is not in the plans.")
    known = always_down(m)
    down = dict.fromkeys((f.name for f in m.flows), 0)
    mask, moments, broken = done, [], []
    for i in ids:
        bit = m.bit[i]
        missing = m.before_mask[bit] & ~mask
        if missing:
            broken.append((i, next(m.changes[b].id for b in range(len(m.changes)) if missing >> b & 1)))
        counted = _cost(m, known, mask, bit)
        for flow, minutes in zip(m.flows, counted, strict=True):
            down[flow.name] += minutes
        half = _halves(m, mask, bit)
        mask |= 1 << bit
        moments.append(Moment(i, m.changes[bit].minutes, half, m.states((mask, -1)), counted))
    return Order(list(ids), moments, down, m.states((mask, -1)), broken)


def why_here(m, ids):
    """For each step, the latest earlier step it could not have gone before, and what stops it."""
    out = {}
    masks = [0]
    for i in ids:
        masks.append(masks[-1] | 1 << m.bit[i])
    for n, i in enumerate(ids):
        bit = m.bit[i]
        if beside := [j for j in ids[:n] if m.bit[j] in m.twins.get(bit, ())]:
            out[i] = {"after": beside[-1], "why": "They move together. No listed traffic uses this one, so no test would show that it went too early", "flow": None}
            continue
        for j in range(n - 1, -1, -1):
            earlier = m.bit[ids[j]]
            if m.before_mask[bit] >> earlier & 1:
                direct = m.changes[bit].needs.get(ids[j])
                out[i] = {"after": ids[j], "why": direct or "A step in between needs it", "flow": None}
                break
            # Had this step gone just before step j, who would be down that is not down now?
            now = m.states((masks[j], -1)), m.states((masks[j + 1], -1))
            early = m.states((masks[j] | 1 << bit, -1))
            hurt = [k for k, t in enumerate(early) if not t.up and now[0][k].up and now[1][k].up]
            if hurt:
                out[i] = {"after": ids[j], "why": early[hurt[0]].reason, "flow": m.flows[hurt[0]].name}
                break
    return out


@dataclass
class Live:
    down_now: list
    now: list
    advice: str  # hold, back, or go
    slack: float | None
    back: Order | None
    stays: list
    rest: Order | None
    spent: dict


def live(m, done_ids, failed=None):
    """Part of the order has run, and perhaps one step failed. Stop here, go back, or go on?"""
    ran = score(m, done_ids)
    if ran.broken:
        raise InputError(f"{ran.broken[0][0]} cannot be done before {ran.broken[0][1]}.")
    done = sum(1 << m.bit[i] for i in done_ids)
    half, tried = -1, None
    if failed is not None:
        if failed not in m.bit or m.bit[failed] < 0 or done >> m.bit[failed] & 1 or m.before_mask[m.bit[failed]] & ~done:
            raise InputError("The failed step is not one that could have been running.")
        tried = m.bit[failed]
        if m.changes[tried].action == "replace":
            half = tried
    known = always_down(m)
    now = m.states((done, half))
    down_now = [f.name for f, t in zip(m.flows, now, strict=True) if not t.up and f.name not in known]
    back, stays = way_back(m, done, half)
    spent = dict(ran.down)
    if tried is not None:
        for f in m.flows:
            if f.name in down_now:
                spent[f.name] += m.changes[tried].minutes + (0 if m.ask(f, (done, -1)).up else m.gap)
    rest = solve(m, done)
    if not failed:
        return Live(down_now, now, "go", None, back, stays, rest, spent)
    if not down_now:
        return Live(down_now, now, "hold", None, back, stays, rest, spent)
    slack = None
    if back:
        slack = min(f.allowed - spent[f.name] - back.down[f.name] for f in m.flows if f.name in down_now)
    return Live(down_now, now, "back" if back else "stuck", slack, back, stays, rest, spent)


def way_back(m, done, half=-1):
    """The cheapest way to put all traffic on its old path and take any bypass off. A half-replaced resource is restored first.
    Steps with no way back are left alone, and so is whatever they needed first."""
    known = always_down(m)
    fixed = 0
    for i, c in enumerate(m.changes):
        if done >> i & 1 and c.no_way_back:
            fixed |= 1 << i | m.before_mask[i] & done
    stays = [c.id for i, c in enumerate(m.changes) if done >> i & 1 and c.no_way_back]
    was = _paths(m, m.start)
    twins = sum(1 << b for b in m.twins if done >> b & 1 and not fixed >> b & 1)

    def step_cost(state, bit):
        """Undoing a replace passes through the same half state as doing it."""
        now = m.states(state)
        between = _halves(m, state[0] & ~(1 << bit), bit)
        out = []
        for n, f in enumerate(m.flows):
            if f.name in known:
                out.append(0)
            elif not now[n].up:
                out.append(m.gap + m.changes[bit].minutes)
            elif between and not between[n].up:
                out.append(m.changes[bit].minutes)
            else:
                out.append(0)
        return out

    lead, start_cost = [], [0] * len(m.flows)
    if half >= 0:
        lead, start_cost = [half], step_cost((done, half), half)

    heap = [((0, 0, 0), done, ())]
    seen = set()
    while heap:
        cost, mask, path = heappop(heap)
        if mask in seen:
            continue
        seen.add(mask)
        if not mask & twins and not m.exposed(mask) and _paths(m, (mask, -1)) == was:
            down = list(start_cost)
            moments, at = [], done
            if lead:
                moments.append(Moment(m.changes[half].id, m.changes[half].minutes, [], m.states((done, -1)), start_cost))
            for i in path:
                counted = step_cost((at, -1), i)
                down = [a + b for a, b in zip(down, counted, strict=True)]
                at &= ~(1 << i)
                moments.append(Moment(m.changes[i].id, m.changes[i].minutes, [], m.states((at, -1)), counted))
            ids = [m.changes[i].id for i in [*lead, *path]]
            return Order(ids, moments, dict(zip((f.name for f in m.flows), down, strict=True)), m.states((mask, -1))), stays
        if len(seen) > MAX_STATES:
            break
        for i in range(len(m.changes)):
            if not mask >> i & 1 or fixed >> i & 1 or not (m.core | twins) >> i & 1 or any(mask >> j & 1 and m.before_mask[j] >> i & 1 for j in range(len(m.changes))):
                continue
            counted = step_cost((mask, -1), i)
            strict = sum(d for d, f in zip(counted, m.flows, strict=True) if not f.allowed)
            nxt = mask & ~(1 << i)
            if nxt not in seen:
                heappush(heap, ((cost[0] + strict, cost[1] + sum(counted), cost[2] + 1), nxt, (*path, i)))
    return None, stays
