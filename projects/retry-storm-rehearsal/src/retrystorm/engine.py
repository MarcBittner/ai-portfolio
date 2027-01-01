"""Event-by-event replay of a failure: every request, try, timeout and abandoned call.

The load is scaled down to a few requests a second with the pool scaled by the same factor, which keeps
waiting times and ratios. The pool starts one call every 1/capacity seconds, first come first served.
It does not notice that a caller has left, as a threaded gunicorn worker does not.
"""

import heapq
import pickle
import random
import threading
from collections import deque
from contextlib import contextmanager

from .model import Action, Bucket, Client, Hop, Outcome, System, Trigger

WARMUP = 10.0
BUCKET = 5.0
ARRIVE, TRY_TIMEOUT, TOTAL_TIMEOUT, RETRY, POOL, DONE, CHANGE = range(7)


class TooLarge(ValueError):
    pass


class _Budget(threading.local):
    left = float("inf")


_budget = _Budget()


@contextmanager
def event_budget(events: int = 6_000_000):
    """Stops one answer that would take the server more than about half a minute on half a processor."""
    _budget.left = events
    try:
        yield
    finally:
        _budget.left = float("inf")


class Call:
    """One request at one layer. Its child is the try now running one layer further in."""

    __slots__ = ("alive", "child", "level", "parent", "policy", "retrying", "start", "token", "tries")

    def __init__(self, level, policy, parent, start):
        self.level, self.policy, self.parent, self.start = level, policy, parent, start
        self.child, self.tries, self.token, self.alive, self.retrying = None, 0, 0, True, False


class Attempt:
    """One call on its way to, or inside, the pool."""

    __slots__ = ("alive", "call", "connected", "pending")

    def __init__(self, call):
        self.call, self.alive, self.connected, self.pending = call, True, False, False


def _client_hop(c: Client) -> Hop:
    return Hop("client", c.tries, c.timeout, None, True, True, True, c.backoff)


def _wait(policy: Hop, tries: int, level: int) -> float:
    doubled = policy.backoff * 2 ** (tries - 1)
    if level == 0:
        return min(doubled, 8.0)
    # Envoy draws from 0 to base x (2^n - 1), at most ten times the base. This is the middle of that range.
    return min(policy.backoff * (2**tries - 1), policy.backoff * 10) / 2


class Replay:
    def __init__(self, system: System, scale: float):
        pool = system.pool
        self.system, self.scale = system, scale
        self.policies = [_client_hop(system.client), *system.hops]
        self.last = len(self.policies) - 1
        self.now, self.seq, self.heap = 0.0, 0, []
        self.queue: deque[Attempt] = deque()
        self.serving: set[Attempt] = set()
        self.pending: deque[Attempt] = deque()
        self.pending_count = self.conns = self.retries_out = 0
        self.conn_cap = None if pool.conn_limit is None else max(1, round(pool.conn_limit * scale))
        self.pending_cap = None if pool.pending_limit is None else round(pool.pending_limit * scale)
        self.retry_cap = None if pool.retry_limit is None else pool.retry_limit * scale
        self.pods, self.slow, self.spike = pool.pods, 1.0, 1.0
        self.down = False
        self.shed = 0.0
        self.pool_busy_until, self.pool_scheduled = 0.0, False
        self.rng = random.Random(7)
        self.arrivals_end = 0.0
        self.arrived: dict[int, int] = {}
        self.good: dict[int, int] = {}
        self.calls: dict[int, int] = {}
        self.waiting: dict[int, int] = {}
        self.sent = 0
        

    def push(self, at, kind, what=None, token=0):
        self.seq += 1
        heapq.heappush(self.heap, (at, self.seq, kind, what, token))

    # --- the calls -------------------------------------------------------------------------------

    def begin(self, level, parent):
        policy = self.policies[level]
        if level == 1 and self.shed:
            # Istio does not apply a route's timeouts and retries while a fault is set on it.
            policy = Hop(policy.name)
        call = Call(level, policy, parent, self.now)
        if parent:
            parent.child = call
        if policy.timeout is not None:
            self.push(self.now + policy.timeout, TOTAL_TIMEOUT, call)
        self.start_try(call)

    def start_try(self, call):
        call.tries += 1
        call.token += 1
        # The proxy next to the pool starts this clock when the try gets a connection, see connect().
        if call.policy.per_try is not None and call.level != self.last:
            self.push(self.now + call.policy.per_try, TRY_TIMEOUT, call, call.token)
        if call.level == 0 and self.shed and self.rng.random() < self.shed:
            self.failed(call, "status")
        elif call.level == self.last:
            self.send(call)
        else:
            self.begin(call.level + 1, call)

    def failed(self, call, why):
        p = call.policy
        # "local": this proxy itself refused, for its limit or for want of a ready pod. It does not retry that.
        wanted = call.level == 0 or (why != "local" and getattr(p, "retry_" + why))
        self.release_retry(call)
        call.child = None
        if wanted and call.tries < p.tries:
            if call.level == self.last and self.retry_cap is not None:
                wanted = self.retries_out < self.retry_cap
                if wanted:
                    call.retrying = True
                    self.retries_out += 1
            if wanted:
                call.token += 1
                self.push(self.now + _wait(p, call.tries, call.level), RETRY, call, call.token)
                return
        self.answer(call, False)

    def answer(self, call, ok):
        call.alive = False
        self.release_retry(call)
        parent = call.parent
        if parent is None:
            if ok and self.now - call.start <= self.system.good_within:
                b = int(call.start // BUCKET)
                self.good[b] = self.good.get(b, 0) + 1
        elif ok:
            self.answer(parent, True)
        else:
            self.failed(parent, "status")

    def release_retry(self, call):
        if call.retrying:
            call.retrying = False
            self.retries_out -= 1

    def abandon(self, node):
        """The caller has left: the layers between stop, the pool is not told."""
        while isinstance(node, Call):
            node.alive = False
            self.release_retry(node)
            node = node.child
        if node is not None:
            node.alive = False
            self.disconnect(node)

    # --- the pool --------------------------------------------------------------------------------

    def send(self, call):
        a = Attempt(call)
        call.child = a
        if self.down:
            a.alive = False
            self.failed(call, "local")
        elif self.conn_cap is None or self.conns < self.conn_cap:
            self.connect(a)
        elif self.pending_cap is None or self.pending_count < self.pending_cap:
            a.pending = True
            self.pending_count += 1
            self.pending.append(a)
        else:
            a.alive = False
            self.failed(call, "local")

    def connect(self, a):
        a.connected = True
        self.conns += 1
        self.sent += 1
        if a.call.policy.per_try is not None:
            self.push(self.now + a.call.policy.per_try, TRY_TIMEOUT, a.call, a.call.token)
        b = int(self.now // BUCKET)
        self.calls[b] = self.calls.get(b, 0) + 1
        if len(self.queue) < self.pods * self.system.pool.backlog_per_pod * self.scale:
            self.queue.append(a)
            self.wake_pool()

    def disconnect(self, a):
        if a.pending:
            a.pending = False
            self.pending_count -= 1
        if a.connected:
            a.connected = False
            self.conns -= 1
            while self.pending and self.conns < self.conn_cap:
                nxt = self.pending.popleft()
                if nxt.pending:
                    nxt.pending = False
                    self.pending_count -= 1
                    self.connect(nxt)

    def wake_pool(self):
        if self.queue and not self.pool_scheduled and self.pods:
            self.pool_scheduled = True
            self.push(max(self.now, self.pool_busy_until), POOL)

    def pool_start(self):
        self.pool_scheduled = False
        if self.queue and self.pods:
            pool = self.system.pool
            a = self.queue.popleft()
            self.pool_busy_until = self.now + pool.service_s * self.slow / (self.pods * pool.slots_per_pod * self.scale)
            if a.alive:
                self.serving.add(a)
                self.push(self.now + pool.service_s * self.slow, DONE, a)
            self.wake_pool()

    def done(self, a):
        self.serving.discard(a)
        if a.alive:
            a.alive = False
            self.disconnect(a)
            self.answer(a.call, True)

    def reset(self, share):
        """Pods go away: their part of the backlog is cut off."""
        keep, cut, due = deque(), [], 0.0
        for a in self.queue:
            due += share
            if due >= 1 - 1e-9:
                due -= 1
                cut.append(a)
            else:
                keep.append(a)
        self.queue = keep
        if share >= 1:
            cut += sorted(self.serving, key=lambda a: a.call.start)
            self.serving.clear()
        for a in cut:
            if a.alive:
                a.alive = False
                self.disconnect(a)
                self.failed(a.call, "reset")

    # --- the run ---------------------------------------------------------------------------------

    def plan(self, trigger: Trigger, end: float):
        pool, stop = self.system.pool, WARMUP + trigger.seconds
        self.arrivals_end = end
        if trigger.kind == "pods":
            gone = min(int(trigger.factor), pool.pods)
            self.push(WARMUP, CHANGE, ("pods", pool.pods - gone, gone / pool.pods))
            self.push(stop, CHANGE, ("pods", pool.pods, 0.0))
        else:
            self.push(WARMUP, CHANGE, (trigger.kind, trigger.factor))
            self.push(stop, CHANGE, (trigger.kind, 1.0))

    def act(self, action: Action, at: float):
        if action.kind == "shed":
            self.push(at, CHANGE, ("shed", action.share))
            self.push(at + action.seconds, CHANGE, ("shed", 0.0))
        elif action.kind == "restart":
            self.push(at, CHANGE, ("pods", 0, 1.0))
            self.push(at + action.ready_s, CHANGE, ("pods", self.system.pool.pods, 0.0))
        elif action.kind == "roll":
            # The Deployment default replaces a quarter at a time and adds the new pods first.
            steps = min(4, self.system.pool.pods)
            for i in range(steps):
                self.push(at + (i + 1) * action.ready_s, CHANGE, ("cut", 1 / steps))
        elif action.kind == "scale":
            self.push(at + action.ready_s, CHANGE, ("pods", action.pods, 0.0))

    def change(self, what, value, cut=0.0):
        if what == "pods":
            self.pods, self.down = value, value == 0
            if cut:
                self.reset(cut)
        elif what == "cut":
            self.reset(value)
        else:
            setattr(self, what, value)
        self.wake_pool()

    def arrive(self):
        b = int(self.now // BUCKET)
        self.arrived[b] = self.arrived.get(b, 0) + 1
        nxt = self.now + 1 / (self.system.rate * self.spike * self.scale)
        if nxt < self.arrivals_end:
            self.push(nxt, ARRIVE)
        self.begin(0, None)

    def go(self, until):
        heap, events, most = self.heap, 0, _budget.left
        while heap and heap[0][0] <= until:
            self.now, _, kind, what, token = heapq.heappop(heap)
            events += 1
            if events > most:
                raise TooLarge("These settings make too many calls to replay here. Lower the tries.")
            if kind == POOL:
                self.pool_start()
            elif kind == TRY_TIMEOUT:
                if what.alive and what.token == token:
                    self.abandon(what.child)
                    self.failed(what, "timeout")
            elif kind == DONE:
                self.done(what)
            elif kind == RETRY:
                if what.alive and what.token == token:
                    self.start_try(what)
            elif kind == ARRIVE:
                self.arrive()
                self.waiting[int(self.now // BUCKET)] = len(self.queue) + self.pending_count
            elif kind == TOTAL_TIMEOUT:
                if what.alive:
                    self.abandon(what.child)
                    self.answer(what, False)
            else:
                self.change(*what)
        _budget.left -= events


def calls_per_request(system: System) -> int:
    """How many calls one request makes when the pool never answers."""
    one = Replay(system, 1.0)
    one.pods = 0
    one.conn_cap = one.pending_cap = one.retry_cap = None
    one.pool_scheduled = True
    one.queue = deque(maxlen=0)
    one.system = System(system.rate, system.client, system.hops, system.pool)
    one.begin(0, None)
    one.go(float("inf"))
    return one.sent


def pick_scale(system: System) -> float:
    rate = min(40.0, max(6.0, 240 / calls_per_request(system)))
    for limit, least in ((system.pool.conn_limit, 8), (system.pool.retry_limit, 2)):
        if limit:
            rate = max(rate, min(80.0, system.rate * least / limit))
    return min(1.0, rate / system.rate)


class Rehearsal:
    """One failure, replayed up to the moment somebody acts, then continued once for each thing they could do."""

    def __init__(self, system: System, trigger: Trigger, until: float):
        self.trigger, self.stop = trigger, WARMUP + trigger.seconds
        self.acted = self.stop + until
        replay = Replay(system, pick_scale(system))
        replay.plan(trigger, float("inf"))
        replay.push(0.0, ARRIVE)
        replay.go(self.acted)
        self.frozen = pickle.dumps(replay)

    def then(self, action: Action, after: float) -> Outcome:
        replay = pickle.loads(self.frozen)
        replay.act(action, self.acted)
        replay.arrivals_end = end = (self.acted + after) // BUCKET * BUCKET
        replay.go(end + replay.system.good_within)
        return _outcome(replay, self.stop, end)


def run(system: System, trigger: Trigger, action: Action | None = None, after: float = 180.0) -> Outcome:
    at = action.at if action else after
    return Rehearsal(system, trigger, at).then(action or Action("wait"), after - at)


def _outcome(r: Replay, stop: float, end: float) -> Outcome:
    scale, buckets = r.scale, []
    for b in range(int(end / BUCKET)):
        arrived, good = r.arrived.get(b, 0) / scale, r.good.get(b, 0) / scale
        calls, waiting = r.calls.get(b, 0) / scale, r.waiting.get(b, 0) / scale
        buckets.append(Bucket(b * BUCKET, arrived, good, arrived - good, calls / BUCKET, waiting))
    ill = [b for b in buckets if b.start + BUCKET > WARMUP and b.bad > 0.01 * b.arrived]
    tail = [b for b in buckets if b.start >= end - 30]
    recovered = sum(b.bad for b in tail) <= 0.01 * sum(b.arrived for b in tail)
    recovery = max(0.0, ill[-1].start + BUCKET - stop) if ill else 0.0
    return Outcome(recovered, recovery if recovered else None, stop, sum(b.bad for b in buckets), buckets)
