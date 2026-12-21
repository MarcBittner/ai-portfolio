import random
import time
from concurrent.futures import ThreadPoolExecutor

from . import stats, store

READ_SHARE = 0.8


def _ops(n: int, seed: int) -> list[tuple]:
    rng = random.Random(seed)
    ops = []
    for _ in range(n):
        run = rng.randrange(store.RUNS)
        metric = rng.choice(store.METRICS)
        if rng.random() < READ_SHARE:
            ops.append(("read", run, metric, 0))
        else:
            ops.append(("log", run, metric, store.STEPS + rng.randrange(1000)))
    return ops


def _do(s: store.Store, op: tuple) -> float:
    kind, run, metric, start = op
    t0 = time.perf_counter()
    if kind == "read":
        s.read_series(run, metric)
    else:
        s.log_batch(run, metric, start, [0.5] * 20)
    return (time.perf_counter() - t0) * 1000


def run_load(s: store.Store, ops: int = 160, concurrency: int = 1, seed: int = 1) -> dict:
    plan = _ops(ops, seed)
    t0 = time.perf_counter()
    if concurrency == 1:
        lat = [_do(s, op) for op in plan]
    else:
        with ThreadPoolExecutor(concurrency) as ex:
            lat = list(ex.map(lambda op: _do(s, op), plan))
    wall = time.perf_counter() - t0
    return {
        "ops": ops,
        "concurrency": concurrency,
        "p50_ms": round(stats.percentile(lat, 0.5), 3),
        "p95_ms": round(stats.percentile(lat, 0.95), 3),
        "p99_ms": round(stats.percentile(lat, 0.99), 3),
        "throughput_ops_s": round(ops / wall, 1),
        "latencies_ms": lat,
    }


def ab(base: str, cand: str, reps: int = 5, ops: int = 160) -> dict:
    """Interleaved repetitions so drift on the host hits both sides equally."""
    sb, sc = store.build(base), store.build(cand)
    run_load(sb, 20, seed=0)
    run_load(sc, 20, seed=0)
    bp, cp, bl, cl = [], [], [], []
    for i in range(reps):
        first, second = (sb, sc) if i % 2 == 0 else (sc, sb)
        r1 = run_load(first, ops, seed=i + 1)
        r2 = run_load(second, ops, seed=i + 1)
        rb, rc = (r1, r2) if first is sb else (r2, r1)
        bp.append(rb["p95_ms"])
        cp.append(rc["p95_ms"])
        bl += rb["latencies_ms"]
        cl += rc["latencies_ms"]
    result = stats.compare(bp, cp)
    result.update(
        base=base,
        cand=cand,
        reps=reps,
        base_p95_runs=bp,
        cand_p95_runs=cp,
        base_latencies_ms=bl,
        cand_latencies_ms=cl,
    )
    return result


def sweep(variant: str, levels=(1, 2, 4, 8, 16), ops: int = 160) -> dict:
    s = store.build(variant)
    run_load(s, 20, seed=0)
    pts = []
    for c in levels:
        r = run_load(s, ops, concurrency=c, seed=7)
        r.pop("latencies_ms")
        pts.append(r)
    return {"variant": variant, "points": pts, "knee": stats.knee(pts)}
