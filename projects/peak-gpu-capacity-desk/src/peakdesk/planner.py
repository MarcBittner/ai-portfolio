"""Places each service on one GPU type, highest priority first."""
from . import queueing as q
from .sample import JOBS, POOLS, SERVICES_CSV
from .schema import Job, PlanRequest, Pool, Service, parse_services


class Fleet:
    def __init__(self, pools: list[Pool]):
        self.pools = {p.gpu: p for p in pools}
        self.free = {p.gpu: p.count for p in pools}
        self.running: list[tuple[Job, int]] = []
        self.paused: list[str] = []
        for job in JOBS:
            held = min(job.gpus, self.free[job.gpu])
            self.free[job.gpu] -= held
            self.running.append((job, held))

    def available(self, gpu: str, pause: bool) -> int:
        return self.free[gpu] + (sum(h for j, h in self.running if j.gpu == gpu and j.can_pause) if pause else 0)

    def take(self, gpu: str, need: int) -> list[str]:
        stopped = []
        for job, held in list(self.running):
            if self.free[gpu] >= need:
                break
            if job.gpu == gpu and job.can_pause and held:
                self.running.remove((job, held))
                self.free[gpu] += held
                stopped.append(job.name)
        self.free[gpu] -= need
        self.paused += stopped
        return stopped


def place(service: Service, rate: float, fleet: Fleet, pause: bool, fallback: bool) -> dict:
    variants = [("full", service.service_ms)]
    if fallback and service.fallback_ms:
        variants.append(("fallback", service.fallback_ms))
    pausing = [False, True] if pause else [False]
    for variant, ms in variants:
        for may_pause in pausing:
            fits = []
            for gpu, pool in fleet.pools.items():
                avail = fleet.available(gpu, may_pause)
                n = q.replicas_needed(rate, ms / pool.speed, service.slots, service.p99_target_ms,
                                      avail // service.gpus_per_replica)
                if n:
                    fits.append((n * service.gpus_per_replica * pool.hourly_usd, gpu, n))
            if fits:
                _, gpu, n = min(fits)
                return commit(service, fleet, gpu, n, variant, ms, rate, rate)
    variant, ms = variants[-1]
    best = None
    for gpu, pool in fleet.pools.items():
        n = fleet.available(gpu, pause) // service.gpus_per_replica
        served = min(rate, q.max_rate(n, ms / pool.speed, service.slots, service.p99_target_ms))
        if served > 0 and (best is None or served > best[0]):
            best = (served, gpu, n)
    if best is None:
        return commit(service, fleet, None, 0, variant, ms, rate, 0.0)
    served, gpu, n = best
    return commit(service, fleet, gpu, n, variant, ms, rate, served)


def commit(service: Service, fleet: Fleet, gpu: str | None, n: int, variant: str, ms: float, rate: float,
           served: float) -> dict:
    met = served >= rate
    out = {"name": service.name, "owner": service.owner, "priority": service.priority, "peak_rps": round(rate),
           "p99_target_ms": service.p99_target_ms, "slots": service.slots,
           "gpus_per_replica": service.gpus_per_replica, "met": met,
           "served_share": 1.0 if met else min(0.99, served / rate), "gpu": gpu, "cloud": None, "replicas": n,
           "gpus": n * service.gpus_per_replica, "p99_ms": None, "replay_p99_ms": None, "utilisation": None,
           "usd_per_hour": 0.0, "usd_per_million": None, "service_ms": None, "actions": []}
    if gpu is None:
        fastest = max(p.speed for p in fleet.pools.values())
        too_slow = q.floor_ms(ms / fastest) >= service.p99_target_ms
        out["actions"] = ["The target is shorter than the model's own p99 time on every GPU type" if too_slow
                          else "No GPUs left that can serve it inside the target"]
        return out
    pool = fleet.pools[gpu]
    eff = ms / pool.speed
    stopped = fleet.take(gpu, out["gpus"])
    if stopped:
        out["actions"].append("Pauses " + ", ".join(stopped))
    if variant == "fallback":
        out["actions"].append("Runs the smaller fallback model")
    if not met:
        out["actions"].append(f"Turns away or defers {1 - out['served_share']:.0%} of peak requests")
    servers = n * service.slots
    out.update(cloud=pool.cloud, service_ms=eff, p99_ms=q.p99_ms(served, eff, servers),
               replay_p99_ms=q.simulate_p99_ms(served, eff, servers), utilisation=served * eff / 1000 / servers,
               usd_per_hour=out["gpus"] * pool.hourly_usd)
    out["usd_per_million"] = out["usd_per_hour"] / (served * 3600) * 1e6
    return out


def ray_serve(services: list[dict]) -> str:
    lines = ["# Starting point for Ray Serve, not tested on a cluster. Add import_path per application.",
             "applications:"]
    for s in services:
        if not s["replicas"]:
            continue
        slug = "-".join("".join(c if c.isalnum() else " " for c in s["name"].lower()).split()) or "service"
        ongoing = s["utilisation"] * s["slots"]
        lines += [f"- name: {slug}", f"  route_prefix: /{slug}", "  deployments:", "  - name: model",
                  f"    max_ongoing_requests: {s['slots']}",
                  f"    ray_actor_options: {{num_gpus: {s['gpus_per_replica']}}}  # {s['gpu']}",
                  "    autoscaling_config:", f"      min_replicas: {max(1, (s['replicas'] + 1) // 2)}",
                  f"      max_replicas: {s['replicas']}",
                  f"      target_ongoing_requests: {max(0.1, round(ongoing, 1))}"]
    return "\n".join(lines) + "\n"


def run(services: list[Service], pools: list[Pool], multiplier: float, pause: bool, fallback: bool):
    fleet = Fleet(pools)
    order = sorted(range(len(services)), key=lambda i: (services[i].priority, i))
    placed = {i: place(services[i], services[i].peak_rps * multiplier, fleet, pause, fallback) for i in order}
    return fleet, [placed[i] for i in order]


def plan(request: PlanRequest) -> dict:
    services = parse_services(request.services_csv or SERVICES_CSV)
    pools = [p.model_copy() for p in POOLS]
    for name, count in (request.counts or {}).items():
        match = next((p for p in pools if p.gpu == name), None)
        if match is None or not 0 <= count <= 2000:
            raise ValueError("GPU counts are 0 to 2000 for H100, A100 and L40S.")
        match.count = count
    fleet, placed = run(services, pools, request.multiplier, request.pause_jobs, request.use_fallback)
    _, plain = run(services, pools, request.multiplier, False, False)
    summary = []
    for p in pools:
        jobs = sum(h for j, h in fleet.running if j.gpu == p.gpu)
        serving = sum(s["gpus"] for s in placed if s["gpu"] == p.gpu)
        summary.append({"gpu": p.gpu, "cloud": p.cloud, "count": p.count, "serving": serving, "jobs": jobs,
                        "free": fleet.free[p.gpu], "hourly_usd": p.hourly_usd})
    return {"services": placed, "pools": summary, "paused_jobs": fleet.paused,
            "met": sum(s["met"] for s in placed), "met_without_levers": sum(s["met"] for s in plain),
            "usd_per_hour": sum(s["usd_per_hour"] for s in placed), "ray_serve_yaml": ray_serve(placed)}
