"""Says why a queue is not clearing, tries the ways out on the model, and picks one."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from .drain import Message, classify
from .sim import Levers, Outcome, Pool, Stream, simulate

__all__ = ["Pool", "Stream", "Verdict", "options", "pick", "try_levers", "verdict"]

EVERY_S = 10.0
RETRY_CAP = 0.1
HORIZON_MIN = 30
TARGET_LOAD = 0.95


@dataclass
class Verdict:
    kind: str
    fresh_gpus: float
    retry_gpus: float
    wait_s: float | None
    eta_s: float | None


def verdict(pool: Pool, queue_gpu_s: float) -> Verdict:
    """`fresh_gpus` is what first attempts need, `retry_gpus` what the pool is asked for once every caller times out."""
    sync = sum(s.rate * s.gpu_s for s in pool.streams if s.reply == "sync")
    hooks = sum(s.rate * s.gpu_s for s in pool.streams if s.reply != "sync")
    fresh, full = sync + hooks, sync * pool.attempts + hooks
    if pool.gpus <= 0 or fresh >= pool.gpus:
        return Verdict("shortage", fresh, full, queue_gpu_s / pool.gpus if pool.gpus > 0 else None, None)
    wait = queue_gpu_s / pool.gpus
    timing_out = sync > 0 and wait >= pool.timeout_s
    if timing_out and full >= pool.gpus:
        return Verdict("feeds_itself", fresh, full, wait, None)
    return Verdict("clears", fresh, full, wait, queue_gpu_s / (pool.gpus - (full if timing_out else fresh)))


def queue_gpu_seconds(pool: Pool, messages: list[Message]) -> float:
    typical = pool.typical()
    return sum(typical.get(m.model) or 1.0 for m in messages)


def refuse_share(pool: Pool) -> float:
    """Smallest share of new callers to turn away so that the rest fit in 95% of the pool."""
    sync = sum(s.rate * s.gpu_s for s in pool.streams if s.reply == "sync")
    hooks = sum(s.rate * s.gpu_s for s in pool.streams if s.reply != "sync")
    if sync <= 0:
        return 0.0
    share = 1 - (TARGET_LOAD * pool.gpus - hooks) / sync
    return min(1.0, max(0.0, math.ceil(share * 100) / 100))


def try_levers(pool: Pool, levers: Levers, messages: list[Message], now: float) -> Outcome:
    verdicts = classify(messages, now, pool.typical(), pool.timeouts(), levers.park_every_s or 0.0)
    return simulate(pool, levers, list(zip(messages, verdicts, strict=True)), now, HORIZON_MIN)


def _candidates(pool: Pool, spare: int, ready_s: float, kind: str) -> list[tuple[str, str, str, Levers]]:
    sync_gpu_s = [s.gpu_s for s in pool.streams if s.reply == "sync"]
    ttl = max(1.0, math.floor(pool.timeout_s - max(sync_gpu_s))) if sync_gpu_s else pool.timeout_s
    every = f"every {EVERY_S:.0f} s"
    out = [("wait", "Wait", "Touch nothing.", Levers())]
    if spare:
        out.append(
            (
                "add",
                f"Add {spare} GPUs",
                f"Ready after {ready_s / 60:.0f} min.",
                Levers(add_gpus=spare, ready_s=ready_s),
            )
        )
    out += [
        ("purge", "Purge the queue", "rabbitmqctl purge_queue", Levers(purge=True)),
        ("ttl", f"Queue-wide {ttl:.0f} s limit", "A message-ttl policy on the queue.", Levers(queue_ttl_s=ttl)),
        ("park", "Park dead jobs once", "One pass of drain.py.", Levers(park=True)),
        (
            "park_cap",
            "Park once and cap retries",
            f"The gateway lets through {RETRY_CAP:.0%} retries.",
            Levers(park=True, retry_cap=RETRY_CAP),
        ),
        ("keep", f"Park dead jobs {every}", "drain.py left running.", Levers(park_every_s=EVERY_S)),
    ]
    if kind == "shortage":
        if spare:
            levers = Levers(park_every_s=EVERY_S, add_gpus=spare, ready_s=ready_s)
            out.append(("keep_add", f"Park {every} and add {spare} GPUs", "drain.py, then the spare GPUs.", levers))
        share = refuse_share(pool)
        if share > 0:
            levers = Levers(park_every_s=EVERY_S, refuse=share)
            out.append(("keep_refuse", f"Park {every} and refuse {share:.0%}", "The gateway answers 429.", levers))
    return out


# Fewer moving parts first: used when two ways out are equally good.
EFFORT = ["wait", "park", "keep", "ttl", "purge", "park_cap", "add", "keep_add", "keep_refuse"]


def pick(rows: list[dict]) -> str:
    """Recovering comes first, then paid webhook jobs, then callers turned away or failed, then effort."""
    pool = [r for r in rows if r["recovered_min"] is not None] or rows
    fewest_lost = min(r["webhook_lost"] for r in pool)
    pool = [r for r in pool if r["webhook_lost"] == fewest_lost]
    fewest_bad = min(r["bad"] for r in pool)
    pool = [r for r in pool if r["bad"] <= fewest_bad * 1.1 + 5]
    return min(pool, key=lambda r: EFFORT.index(r["id"]))["id"]


def outcome_row(o: Outcome, pool: Pool, slo: float) -> dict:
    callers_30d = sum(s.rate for s in pool.streams if s.reply == "sync") * 30 * 86400
    budget = callers_30d * (1 - slo / 100)
    bad = o.failed + o.refused
    return {
        "recovered_min": o.recovered_min,
        "failed": o.failed,
        "refused": o.refused,
        "bad": bad,
        "webhook_lost": o.webhook_lost,
        "late_gpu_min": round(o.late_gpu_min),
        "budget": round(bad / budget, 4) if budget else None,
        "served_share": [round(s / a, 3) if a else None for s, a in zip(o.served, o.asked, strict=True)],
        "depth": o.depth,
    }


def options(pool: Pool, messages: list[Message], now: float, spare: int, ready_s: float, slo: float) -> dict:
    v = verdict(pool, queue_gpu_seconds(pool, messages))
    rows = []
    for id_, title, how, levers in _candidates(pool, spare, ready_s, v.kind):
        o = try_levers(pool, levers, messages, now)
        row = {"id": id_, "title": title, "how": how, "levers": asdict(levers), **outcome_row(o, pool, slo)}
        row["why"] = _why(id_, row, pool, v, spare)
        rows.append(row)
    best = pick(rows)
    chosen = next(r for r in rows if r["id"] == best)
    return {"rows": rows, "pick": best, "because": _because(chosen, rows, pool, v), "minutes": HORIZON_MIN}


def _n(value: float, one: str, many: str) -> str:
    return f"{value:,.0f} {one if round(value) == 1 else many}"


def _why(id_: str, row: dict, pool: Pool, v: Verdict, spare: int) -> str:
    back = row["recovered_min"] is not None
    lost = row["webhook_lost"]
    lost_text = f" It deletes {_n(lost, 'webhook job', 'webhook jobs')} that no gateway retries." if lost else ""
    has_sync = any(s.reply == "sync" for s in pool.streams)
    if id_ == "wait":
        if back:
            return "The pool has room, so the queue empties by itself."
        if v.kind == "clears":
            return f"It empties by itself, but not within {HORIZON_MIN} minutes."
        return f"The pool is asked for {v.retry_gpus:.0f} GPUs of work and has {pool.gpus}."
    if id_ == "add":
        if back:
            return "The extra GPUs are enough to catch up."
        return f"{pool.gpus + spare} GPUs against {v.retry_gpus:.0f} asked for, and they first work through dead jobs."
    if id_ == "purge":
        if back or not has_sync:
            return "It empties the queue." + lost_text
        return "The callers still on the line retry and fill it again." + lost_text
    if id_ == "ttl":
        return (
            "It cannot tell a caller on the line from a webhook." + lost_text
            if lost
            else "Old jobs expire at the front."
        )
    if id_ == "park":
        if back:
            return "Dead jobs leave and the rest fits."
        return "What is left still waits longer than callers do, so new jobs die behind it."
    if id_ == "park_cap":
        return "Fewer copies arrive, but callers who time out get no second try."
    if id_ == "keep":
        if back:
            return (
                f"Every {EVERY_S:.0f} s, jobs that would die before the next pass leave. GPUs only see jobs that count."
            )
        return "No GPU time is wasted, but there are still more callers than GPUs."
    if id_ == "keep_add":
        return "Dead jobs leave now and the extra GPUs cover the real demand." if back else "Still short of GPUs."
    return "The callers let in fit the pool. The others get a quick no." if back else "Still short of GPUs."


def _because(chosen: dict, rows: list[dict], pool: Pool, v: Verdict) -> str:
    wait = next(r for r in rows if r["id"] == "wait")
    if chosen["recovered_min"] is None:
        text = f"Nothing here brings the service back within {HORIZON_MIN} minutes. This does the least harm."
        if v.kind == "shortage":
            need = math.ceil(v.fresh_gpus / TARGET_LOAD) - pool.gpus
            text += f" Serving everybody takes about {_n(need, 'more GPU', 'more GPUs')}."
        return text
    if chosen["id"] == "wait":
        if wait["bad"] or wait["webhook_lost"]:
            text = f"The queue clears by itself. {_n(wait['bad'], 'caller goes', 'callers go')} without an answer"
            if wait["webhook_lost"]:
                text += f" and {_n(wait['webhook_lost'], 'webhook job is', 'webhook jobs are')} lost"
            text += ", and no other way out does better by enough to be worth the risk."
        else:
            text = "Nobody is losing anything, and no other way out does better by enough to be worth the risk."
        park = next(r for r in rows if r["id"] == "park")
        saved = wait["late_gpu_min"] - park["late_gpu_min"]
        if saved >= 1:
            text += f" Parking the second copies once is safe and saves {_n(saved, 'GPU minute', 'GPU minutes')}."
        return text
    parts = [f"Service is back after about {_n(chosen['recovered_min'], 'minute', 'minutes')}."]
    if wait["bad"] > chosen["bad"]:
        parts.append(
            f"{chosen['bad']:,} callers go without an answer in {HORIZON_MIN} minutes instead of {wait['bad']:,}."
        )
    if not chosen["webhook_lost"]:
        faster = [r for r in rows if r["webhook_lost"] and r["recovered_min"] is not None and r["bad"] <= chosen["bad"]]
        if faster:
            r = min(faster, key=lambda r: r["bad"])
            parts.append(f"“{r['title']}” fails fewer callers but deletes {r['webhook_lost']:,} webhook jobs.")
        else:
            parts.append("No webhook job is lost.")
    if chosen["id"] == "keep_refuse":
        keep = next(r for r in rows if r["id"] == "keep")
        extra = chosen["bad"] - keep["bad"]
        if extra > 0 and keep["recovered_min"] is None:
            parts.append(
                f"It fails {_n(extra, 'more caller', 'more callers')} than parking alone, but they hear no at once. "
                f"With parking alone the service stays under target, and a failing caller waits through "
                f"{_n(pool.attempts, 'attempt', 'attempts')} first."
            )
        need = math.ceil(v.fresh_gpus / TARGET_LOAD) - pool.gpus
        parts.append(f"Serving everybody takes about {_n(need, 'more GPU', 'more GPUs')}.")
    return " ".join(parts)
