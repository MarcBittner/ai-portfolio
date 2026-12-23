"""Root cause, proposed change, alert timing and the status update, all derived from simulated signals."""

import math

from .incidents import Incident
from .sim import Settings, healthy, simulate, totals


def first(rows: list[dict], test) -> int | None:
    return next((r["minute"] for r in rows if test(r)), None)


def findings(settings: Settings, rows: list[dict]) -> list[dict]:
    """Ordered by when each signal first appeared, so the earliest is the root cause."""
    found = []
    short = first(rows, lambda r: min(r["batch_s"], settings.function_timeout_s) > settings.visibility_timeout_s)
    if short is not None:
        found.append(
            {
                "minute": short,
                "part": "queue",
                "cause": "Visibility timeout is shorter than one batch takes",
                "evidence": f"A batch takes {rows[short]['batch_s']:g} s. SQS makes the message visible again after "
                f"{settings.visibility_timeout_s} s, so a second Lambda picks it up while the first still runs.",
            }
        )
    slow = first(rows, lambda r: r["batch_s"] > settings.function_timeout_s)
    if slow is not None:
        found.append(
            {
                "minute": slow,
                "part": "function",
                "cause": "Function times out before the batch finishes",
                "evidence": f"A batch needs {rows[slow]['batch_s']:g} s and the function stops at "
                f"{settings.function_timeout_s} s.",
            }
        )
    throttled = first(rows, lambda r: r["write_throttled"] > 0)
    if throttled is not None:
        worst = max(r["write_throttled"] for r in rows)
        found.append(
            {
                "minute": throttled,
                "part": "table",
                "cause": "DynamoDB write capacity is too low",
                "evidence": f"The table accepts {settings.table_write_units} writes a second. Up to {worst:,} writes "
                f"a minute are throttled, retried {settings.max_receive_count} times, then dead-lettered.",
            }
        )
    capped = first(rows, lambda r: r["at_limit"] and r["oldest_s"] > 60)
    if capped is not None and short is None and throttled is None and slow is None:
        found.append(
            {
                "minute": capped,
                "part": "function",
                "cause": "Lambda reserved concurrency is too low",
                "evidence": f"All {settings.reserved_concurrency} executions are busy while "
                f"{rows[capped]['arrived']:,} messages a minute arrive. The queue only grows.",
            }
        )
    return sorted(found, key=lambda f: f["minute"])


def propose(incident: Incident) -> Settings:
    """Smallest round-number settings that cover the worst traffic in the incident."""
    s, t = incident.settings, incident.traffic
    seconds = max(t.batch_seconds, t.release_batch_seconds or 0)
    peak = max(t.base_per_min, t.spike_per_min if t.spike_end > t.spike_start else 0)
    timeout = max(s.function_timeout_s, math.ceil(seconds * 1.5))
    concurrency = math.ceil(peak * seconds / (60 * s.batch_size) * 1.2)
    writes = math.ceil(peak / 60 * 1.2 / 10) * 10
    return s.model_copy(
        update={
            "function_timeout_s": timeout,
            # AWS guidance for SQS event sources: at least six times the function timeout.
            "visibility_timeout_s": max(s.visibility_timeout_s, 6 * timeout),
            "reserved_concurrency": max(s.reserved_concurrency, concurrency),
            "table_write_units": max(s.table_write_units, writes),
        }
    )


def terraform_diff(incident: Incident, new: Settings) -> str:
    old = incident.settings.model_dump()
    lines = [f"# {incident.queue}.tfvars"]
    for name, value in new.model_dump().items():
        if value != old[name]:
            lines += [f"-{name} = {old[name]}", f"+{name} = {value}"]
        else:
            lines.append(f" {name} = {value}")
    return "\n".join(lines)


def monitors(incident: Incident, settings: Settings) -> list[dict]:
    q, f, t = incident.queue, incident.function, incident.table
    vis_ms = settings.visibility_timeout_s * 1000
    specs = [
        (
            "Oldest message older than 5 minutes",
            f"max(last_5m):max:aws.sqs.approximate_age_of_oldest_message{{queuename:{q}}} > 300",
            lambda r: r["oldest_s"] > 300,
        ),
        (
            "Batch time close to the visibility timeout",
            f"max(last_5m):max:aws.lambda.duration.maximum{{functionname:{f}}} > {int(vis_ms * 0.8)}",
            lambda r: r["batch_s"] * 1000 > vis_ms * 0.8,
        ),
        (
            "DynamoDB writes throttled",
            f"sum(last_5m):sum:aws.dynamodb.write_throttle_events{{tablename:{t}}}.as_count() > 0",
            lambda r: r["write_throttled"] > 0,
        ),
        (
            "Messages in the dead-letter queue",
            f"max(last_5m):max:aws.sqs.approximate_number_of_messages_visible{{queuename:{q}-dlq}} > 0",
            lambda r: r["dead"] > 0,
        ),
    ]
    rows = simulate(settings, incident.traffic)
    return [{"name": name, "query": query, "fires_at": first(rows, test)} for name, query, test in specs]


def status_update(incident: Incident, found: list[dict], rows: list[dict], fixed: list[dict]) -> str:
    t, after = totals(rows), totals(fixed)
    cause = found[0]["cause"] if found else "not identified from these signals"
    outcome = "holds" if healthy(fixed) else "does not hold"
    impact = (
        f"Impact: oldest message waited {t['peak_oldest_s'] // 60} min, {t['duplicates']:,} duplicate sends, "
        f"{t['dead']:,} messages dead-lettered."
    )
    replayed = (
        f"Change under review: replayed against the same traffic it {outcome} "
        f"(oldest {after['peak_oldest_s'] // 60} min, {after['duplicates']:,} duplicates, "
        f"{after['dead']:,} dead-lettered)."
    )
    return "\n".join(
        [
            f"Incident: {incident.title.lower()} ({incident.queue})",
            impact,
            f"Root cause: {cause}.",
            replayed,
            "Next: review the Terraform plan, apply in staging, then production.",
        ]
    )


def report(incident: Incident, candidate: Settings) -> dict:
    rows = simulate(incident.settings, incident.traffic)
    fixed = simulate(candidate, incident.traffic)
    found = findings(incident.settings, rows)
    return {
        "before": {"rows": rows, "totals": totals(rows), "healthy": healthy(rows)},
        "after": {"rows": fixed, "totals": totals(fixed), "healthy": healthy(fixed), "findings": findings(candidate, fixed)},
        "findings": found,
        "terraform": terraform_diff(incident, candidate),
        "monitors": monitors(incident, incident.settings),
        "ticket_minute": incident.ticket_minute,
        "update": status_update(incident, found, rows, fixed),
    }
