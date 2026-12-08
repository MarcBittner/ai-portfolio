"""Minute-by-minute fleet simulation: live games are pinned to one pod, so a pod can only leave when its games end."""
import math
from collections import defaultdict
from dataclasses import asdict, dataclass

CAP = 50
STARTUP = 3
WARMUP = 55
TICKS = 180
ROLLOUT_AT = 20
MAX_WAIT = 3
DURATIONS = ((10, 0.3), (25, 0.5), (50, 0.2))

BOUNDS = {
    "min_pods": (10, 400, int),
    "max_pods": (50, 1200, int),
    "target_util": (0.4, 0.9, float),
    "headroom_pct": (0, 60, int),
    "scale_up_step_pct": (5, 200, int),
    "scale_in_cooldown": (1, 30, int),
    "rollout_batch_pct": (2, 50, int),
    "drain_deadline_min": (0, 90, int),
    "scale_in": (None, None, str),
}


@dataclass
class Policy:
    min_pods: int = 40
    max_pods: int = 600
    target_util: float = 0.7
    headroom_pct: int = 10
    scale_up_step_pct: int = 25
    scale_in_cooldown: int = 10
    rollout_batch_pct: int = 10
    drain_deadline_min: int = 60
    scale_in: str = "drain"


NAIVE = Policy(min_pods=20, max_pods=300, target_util=0.85, headroom_pct=0, scale_up_step_pct=10,
               scale_in_cooldown=1, rollout_batch_pct=50, drain_deadline_min=2, scale_in="terminate")


def validate(raw: dict) -> tuple[Policy | None, list[str]]:
    errs, out = [], asdict(Policy())
    for k, v in raw.items():
        if k not in BOUNDS:
            errs.append(f"unknown setting '{k}'")
            continue
        lo, hi, typ = BOUNDS[k]
        if k == "scale_in":
            if v not in ("drain", "terminate"):
                errs.append("scale_in must be 'drain' or 'terminate'")
            else:
                out[k] = v
            continue
        if isinstance(v, bool) or not isinstance(v, int | float):
            errs.append(f"{k} must be a number")
            continue
        if not lo <= v <= hi:
            errs.append(f"{k}={v} is outside {lo}..{hi}")
            continue
        out[k] = typ(v)
    if not errs and out["min_pods"] > out["max_pods"]:
        errs.append("min_pods is above max_pods")
    return (None, errs) if errs else (Policy(**out), [])


def _arrivals(name: str) -> list[int]:
    n = WARMUP + TICKS
    out = []
    for i in range(n):
        t = i - WARMUP
        if name == "steady":
            v = 110
        elif name == "viral":
            if t < 40:
                v = 50
            elif t < 50:
                v = 50 + 45 * (t - 40)
            elif t < 80:
                v = 500
            elif t < 100:
                v = 500 - 22 * (t - 80)
            else:
                v = 60
        elif name == "evening":
            v = 40 + min(max(t, 0), 120) * 2
        else:
            raise KeyError(name)
        out.append(v)
    return out


SCENARIOS = {
    "steady": "Steady evening, about 5,600 live games, rollout at minute 20",
    "viral": "Viral video: arrivals jump 10x in 10 minutes at minute 40, rollout already running at minute 20",
    "evening": "Evening ramp: arrivals grow 6x over two hours, rollout at minute 20",
}


def _split(n: int) -> list[tuple[int, int]]:
    a = round(n * DURATIONS[0][1])
    c = round(n * DURATIONS[2][1])
    return [(DURATIONS[0][0], a), (DURATIONS[1][0], n - a - c), (DURATIONS[2][0], c)]


class _Pod:
    __slots__ = ("id", "ver", "state", "ready_at", "ends", "games", "cordon_t")

    def __init__(self, pid, ver, ready_at):
        self.id, self.ver, self.ready_at = pid, ver, ready_at
        self.state, self.ends, self.games, self.cordon_t = "starting", defaultdict(int), 0, 0


def run(scenario: str, p: Policy, rollout: bool = True) -> dict:
    arr = _arrivals(scenario)
    pods: list[_Pod] = []
    queue: list[list[int]] = []
    seq = 0
    killed = rejected = pod_min = 0
    waits = defaultdict(int)
    peak = 0
    trace, last_in = [], -99
    done_t = None
    util_sum = util_n = 0

    def spawn(t, ver, ready_at=None):
        nonlocal seq
        seq += 1
        pod = _Pod(seq, ver, t + STARTUP if ready_at is None else ready_at)
        pods.append(pod)

    games0 = arr[0] * 25
    for _ in range(max(p.min_pods, math.ceil(games0 / (CAP * p.target_util)))):
        spawn(-WARMUP, 1, -WARMUP)
    for pod in pods:
        pod.state = "ready"

    for i, n in enumerate(arr):
        t = i - WARMUP
        for pod in pods:
            e = pod.ends.pop(t, 0)
            pod.games -= e
        for pod in list(pods):
            if pod.state == "cordoned":
                if pod.games == 0:
                    pods.remove(pod)
                elif t - pod.cordon_t >= p.drain_deadline_min:
                    if t >= 0:
                        killed += pod.games
                    pods.remove(pod)
            elif pod.state == "starting" and pod.ready_at <= t:
                pod.state = "ready"

        keep = []
        for q in queue:
            if t - q[0] <= MAX_WAIT:
                keep.append(q)
            elif t >= 0:
                rejected += q[2]
        queue = keep
        for dur, k in _split(n):
            queue.append([t, dur, k])
        serving = [x for x in pods if x.state == "ready"]
        newq = []
        for q in queue:
            at, dur, k = q
            for pod in sorted(serving, key=lambda x: x.games):
                if k == 0:
                    break
                take = min(CAP - pod.games, k)
                if take > 0:
                    pod.games += take
                    pod.ends[t + dur] += take
                    k -= take
                    placed = take
                    if t >= 0:
                        waits[t - at] += placed
            if k:
                newq.append([at, dur, k])
        queue = newq

        total = sum(x.games for x in pods) + sum(q[2] for q in queue)
        live = [x for x in pods if x.state != "cordoned"]
        want = math.ceil(total * (1 + p.headroom_pct / 100) / (CAP * p.target_util))
        old_live = [x for x in live if x.ver == 1]
        ver = 2 if rollout and t >= ROLLOUT_AT else 1
        if ver == 2 and old_live:
            want += math.ceil(want * p.rollout_batch_pct / 100)
        want = max(p.min_pods, min(p.max_pods, want))

        if len(live) < want:
            add = min(want - len(live), max(1, math.ceil(len(live) * p.scale_up_step_pct / 100)), p.max_pods - len(pods))
            for _ in range(max(add, 0)):
                spawn(t, ver)
        elif len(live) > want and t - last_in >= p.scale_in_cooldown:
            cand = sorted((x for x in live if x.state == "ready"), key=lambda x: (x.games, -x.id))
            cut = min(len(live) - want, max(1, math.ceil(len(live) * 0.1)))
            for pod in cand[:cut]:
                if pod.games == 0 or p.scale_in == "terminate":
                    if t >= 0:
                        killed += pod.games
                    pods.remove(pod)
                    last_in = t
                elif p.scale_in == "drain":
                    pod.state, pod.cordon_t = "cordoned", t

        if rollout and t >= ROLLOUT_AT and old_live:
            ready_new = sum(1 for x in pods if x.state == "ready" and x.ver == 2)
            ready_all = sum(1 for x in pods if x.state == "ready")
            need = math.ceil(total / (CAP * 0.95))
            room = ready_all - need
            batch = max(1, math.ceil(len(live) * p.rollout_batch_pct / 100))
            n_cord = min(batch, len(old_live), max(room, 0) if ready_new else 0)
            for pod in sorted((x for x in old_live if x.state == "ready"), key=lambda x: x.games)[:n_cord]:
                pod.state, pod.cordon_t = "cordoned", t
        if rollout and t >= ROLLOUT_AT and done_t is None and not any(x.ver == 1 for x in pods):
            done_t = t

        if t >= 0:
            pod_min += len(pods)
            peak = max(peak, len(pods))
            cap_live = sum(1 for x in pods if x.state == "ready") * CAP
            if cap_live:
                util_sum += sum(x.games for x in pods) / cap_live
                util_n += 1
            trace.append({"t": t, "pods": len(pods), "games": sum(x.games for x in pods),
                          "queue": sum(q[2] for q in queue), "killed": killed})

    placed_total = sum(waits.values()) or 1
    slow = sum(v for k, v in waits.items() if k >= 1)
    res = {
        "games_killed": killed, "players_turned_away": rejected, "waited_over_1min_pct": round(100 * slow / placed_total, 2),
        "peak_pods": peak, "pod_minutes": pod_min, "avg_utilisation_pct": round(100 * util_sum / max(util_n, 1), 1),
        "peak_live_games": max(x["games"] for x in trace), "rollout_finished_min": done_t if rollout else None,
        "rollout_finished": (done_t is not None) if rollout else True,
    }
    fails = []
    if killed:
        fails.append(f"{killed} live games were killed")
    if rejected:
        fails.append(f"{rejected} games were turned away (waited over {MAX_WAIT} min)")
    if res["waited_over_1min_pct"] > 1:
        fails.append(f"{res['waited_over_1min_pct']}% of games waited over a minute")
    if not res["rollout_finished"]:
        fails.append("rollout did not finish inside the window")
    return {"metrics": res, "pass": not fails, "fails": fails, "trace": trace[::2]}
