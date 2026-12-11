"""Discrete-event model of a virtual phone cloud: pools of streamed virtual-phone slots on hosts, a warm pool, a bounded admission queue."""
import heapq
import math
import random
from dataclasses import asdict, dataclass

HORIZON_MIN = 90
SLO_P95_WAIT_S = 30.0
SLO_REJECT_PCT = 1.0
MAX_WAIT_S = 120.0

POOLS = {
    "vp-east": {"label": "Virtual phones, East region (bare-metal hosts)", "spp": 8, "boot_s": 45, "recycle_s": 20, "mean_min": 6.0, "rate": 4.5, "host_cost_h": 1.10, "lead_weeks": 8},
    "vp-west": {"label": "Virtual phones, West region (cloud VMs)", "spp": 6, "boot_s": 25, "recycle_s": 10, "mean_min": 5.0, "rate": 5.0, "host_cost_h": 0.60, "lead_weeks": 1},
    "ai-work": {"label": "Approved-AI workspaces (GPU hosts)", "spp": 2, "boot_s": 90, "recycle_s": 60, "mean_min": 12.0, "rate": 1.4, "host_cost_h": 1.10, "lead_weeks": 8},
}
SIGMA = 0.6
# Seed streams of the base lab, so this variant reproduces its tested numbers.
_SEED_KEY = {"vp-east": "ios-sim", "vp-west": "android-emu", "ai-work": "mac-build"}

SCENARIOS = {
    "steady": {"label": "Steady day", "text": "Average load, no surprises.", "mult": [(0, 1.0)], "loss": None},
    "launch": {"label": "Agency onboarding", "text": "A large regulated customer brings its staff online at minute 20: sign-ins step to 3.5x for 40 minutes.", "mult": [(0, 1.0), (20, 3.5), (60, 1.0)], "loss": None},
    "growth": {"label": "Six months of growth", "text": "Steady load at 2x what the fleet was sized for.", "mult": [(0, 2.0)], "loss": None},
    "hostloss": {"label": "Lose two East hosts", "text": "Load 1.3x. At minute 30 two East bare-metal hosts fail; replacements take 45 minutes.", "mult": [(0, 1.3)], "loss": {"pool": "vp-east", "at_min": 30, "hosts": 2, "replace_min": 45}},
}


@dataclass(frozen=True)
class Plan:
    east_hosts: int = 6
    west_hosts: int = 7
    ai_hosts: int = 15
    warm_pct: int = 30
    queue_cap: int = 40

    def hosts(self, pool: str) -> int:
        return {"vp-east": self.east_hosts, "vp-west": self.west_hosts, "ai-work": self.ai_hosts}[pool]


BOUNDS = {"east_hosts": (1, 60), "west_hosts": (1, 60), "ai_hosts": (1, 60), "warm_pct": (0, 60), "queue_cap": (0, 400)}
DEFAULT = Plan()


def validate(raw: dict) -> tuple[Plan | None, list[str]]:
    errs, out = [], {}
    for k, (lo, hi) in BOUNDS.items():
        v = raw.get(k, getattr(DEFAULT, k))
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v):
            errs.append(f"{k} must be a whole number")
        elif not lo <= v <= hi:
            errs.append(f"{k}={int(v)} outside {lo}-{hi}")
        else:
            out[k] = int(v)
    return (None, errs) if errs else (Plan(**out), [])


def _mult(sc: dict, t_min: float) -> float:
    m = 1.0
    for at, v in sc["mult"]:
        if t_min >= at:
            m = v
    return m


def _arrivals(pool: str, sc: dict, rng: random.Random) -> list[tuple[float, float]]:
    cfg = POOLS[pool]
    peak = cfg["rate"] * max(v for _, v in sc["mult"])
    mu = math.log(cfg["mean_min"] * 60) - SIGMA**2 / 2
    out, t = [], 0.0
    while True:
        t += rng.expovariate(peak / 60.0)
        if t >= HORIZON_MIN * 60:
            return out
        if rng.random() <= cfg["rate"] * _mult(sc, t / 60) / peak:
            out.append((t, rng.lognormvariate(mu, SIGMA)))


def _pct(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


def run_pool(pool: str, scenario: str, plan: Plan, seed: int = 7) -> dict:
    cfg, sc = POOLS[pool], SCENARIOS[scenario]
    rng = random.Random(f"{seed}-{_SEED_KEY[pool]}-{scenario}")
    arrivals = _arrivals(pool, sc, rng)
    hosts = plan.hosts(pool)
    s = {"total": hosts * cfg["spp"], "busy": 0, "booting": 0, "pending_loss": 0}
    s["ready"] = min(s["total"], round(s["total"] * plan.warm_pct / 100))
    s["cold"] = s["total"] - s["ready"]
    warm_target = round(s["total"] * plan.warm_pct / 100)
    q: list[tuple[float, float]] = []
    ev: list[tuple[float, int, str, float]] = []
    seq = [0]

    def push(t: float, kind: str, x: float = 0.0) -> None:
        seq[0] += 1
        heapq.heappush(ev, (t, seq[0], kind, x))

    for t, d in arrivals:
        push(t, "arrive", d)
    loss = sc["loss"] if sc["loss"] and sc["loss"]["pool"] == pool else None
    if loss:
        push(loss["at_min"] * 60, "loss")
    waits: list[float] = []
    c = {"rejected": 0, "timeouts": 0, "started": 0, "cold_starts": 0}
    busy_area = cap_area = last_t = next_sample = 0.0
    qlen: list[int] = []
    end = HORIZON_MIN * 60

    def start(now: float, arrived: float, dur: float, boot: float) -> None:
        s["busy"] += 1
        c["started"] += 1
        c["cold_starts"] += boot > 0
        waits.append(now - arrived + boot)
        push(now + boot + dur, "release")

    def feed(now: float) -> None:
        while q:
            arrived, dur = q[0]
            if now - arrived > MAX_WAIT_S:
                q.pop(0)
                c["timeouts"] += 1
                continue
            if s["ready"] > 0:
                s["ready"] -= 1
                boot = 0
            elif s["cold"] > 0:
                s["cold"] -= 1
                boot = cfg["boot_s"]
            else:
                return
            q.pop(0)
            start(now, arrived, dur, boot)

    def top_up(now: float) -> None:
        while s["cold"] > 0 and s["ready"] + s["booting"] < warm_target:
            s["cold"] -= 1
            s["booting"] += 1
            push(now + cfg["boot_s"], "booted")

    while ev:
        t, _, kind, x = heapq.heappop(ev)
        if t > end + 1800:
            break
        dt = min(t, end) - min(last_t, end)
        busy_area += s["busy"] * dt
        cap_area += s["total"] * dt
        last_t = t
        while next_sample <= min(t, end - 1):
            qlen.append(len(q))
            next_sample += 60
        if kind == "arrive":
            if s["ready"] > 0:
                s["ready"] -= 1
                start(t, t, x, 0)
                top_up(t)
            elif s["cold"] > 0:
                s["cold"] -= 1
                start(t, t, x, cfg["boot_s"])
                top_up(t)
            elif len(q) < plan.queue_cap:
                q.append((t, x))
            else:
                c["rejected"] += 1
        elif kind == "release":
            s["busy"] -= 1
            push(t + cfg["recycle_s"], "recycled")
        elif kind == "recycled":
            if s["pending_loss"]:
                s["pending_loss"] -= 1
                s["total"] -= 1
                continue
            s["cold"] += 1
            feed(t)
            top_up(t)
        elif kind == "booted":
            s["booting"] -= 1
            s["ready"] += 1
            feed(t)
        elif kind == "loss" and loss:
            k = loss["hosts"] * cfg["spp"]
            for _ in range(k):
                if s["ready"]:
                    s["ready"] -= 1
                    s["total"] -= 1
                elif s["cold"]:
                    s["cold"] -= 1
                    s["total"] -= 1
                else:
                    s["pending_loss"] += 1
            push(t + loss["replace_min"] * 60, "replace", k)
        elif kind == "replace":
            s["total"] += int(x)
            s["cold"] += int(x)
            feed(t)
            top_up(t)
    while len(qlen) < HORIZON_MIN:
        qlen.append(len(q))
    offered = len(arrivals)
    p95 = _pct(waits, 0.95)
    failed = 100 * (c["rejected"] + c["timeouts"]) / offered if offered else 0.0
    return {
        "pool": pool, "label": cfg["label"], "hosts": hosts, "slots": hosts * cfg["spp"], "offered": offered, "started": c["started"],
        "p50_wait_s": round(_pct(waits, 0.5), 1), "p95_wait_s": round(p95, 1),
        "rejected": c["rejected"], "timed_out": c["timeouts"], "failed_pct": round(failed, 2),
        "util_pct": round(busy_area / cap_area * 100, 1) if cap_area else 0.0,
        "cold_pct": round(100 * c["cold_starts"] / c["started"], 1) if c["started"] else 0.0,
        "cost_h": round(hosts * cfg["host_cost_h"], 2), "queue": qlen[:HORIZON_MIN],
        "slo_ok": p95 <= SLO_P95_WAIT_S and failed <= SLO_REJECT_PCT,
    }


def run(scenario: str, plan: Plan) -> dict:
    pools = [run_pool(p, scenario, plan) for p in POOLS]
    return {"scenario": scenario, "plan": asdict(plan), "pools": pools,
            "cost_h": round(math.fsum(p["cost_h"] for p in pools), 2), "pass": all(p["slo_ok"] for p in pools),
            "fails": [p["pool"] for p in pools if not p["slo_ok"]]}
