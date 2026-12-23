"""Minute-by-minute model of an SNS -> SQS -> Lambda -> DynamoDB chain."""

import math
from dataclasses import dataclass

from pydantic import BaseModel, Field

MINUTES = 60


class Settings(BaseModel):
    """Field names match the Terraform variables in infra/variables.tf."""

    reserved_concurrency: int = Field(ge=1, le=1000)
    batch_size: int = Field(ge=1, le=10)
    function_timeout_s: int = Field(ge=1, le=900)
    visibility_timeout_s: int = Field(ge=1, le=43200)
    table_write_units: int = Field(ge=1, le=40000)
    max_receive_count: int = Field(ge=1, le=20)


@dataclass(frozen=True)
class Traffic:
    base_per_min: int
    spike_per_min: int
    spike_start: int
    spike_end: int
    batch_seconds: float
    # A release at this minute changes how long one batch takes.
    release_minute: int | None = None
    release_batch_seconds: float | None = None

    def arrivals(self, minute: int) -> int:
        return self.spike_per_min if self.spike_start <= minute < self.spike_end else self.base_per_min

    def seconds(self, minute: int) -> float:
        if self.release_minute is not None and minute >= self.release_minute:
            return self.release_batch_seconds
        return self.batch_seconds


def simulate(settings: Settings, traffic: Traffic) -> list[dict]:
    queue: list[list[float]] = []  # [minute enqueued, messages]
    rows = []
    dead = 0.0
    duplicates = 0.0
    for minute in range(MINUTES):
        arrived = traffic.arrivals(minute)
        queue.append([minute, arrived])
        seconds = traffic.seconds(minute)
        timed_out = seconds > settings.function_timeout_s
        busy = min(seconds, settings.function_timeout_s)
        polled_capacity = settings.reserved_concurrency * settings.batch_size * 60 / busy
        # A message still being processed when it becomes visible again is handed out once more.
        deliveries = max(1, math.ceil(busy / settings.visibility_timeout_s))
        waiting = sum(n for _, n in queue)
        attempted = min(waiting, polled_capacity / deliveries)
        writable = settings.table_write_units * 60 / deliveries
        succeeded = 0.0 if timed_out else min(attempted, writable)
        failed = attempted - succeeded
        fail_share = failed / attempted if attempted else 0.0
        to_dead = failed * fail_share ** (settings.max_receive_count - 1)
        duplicated = succeeded * (deliveries - 1)
        dead += to_dead
        duplicates += duplicated

        remove = succeeded + to_dead
        while queue and remove > 1e-9:
            take = min(remove, queue[0][1])
            queue[0][1] -= take
            remove -= take
            if queue[0][1] <= 1e-9:
                queue.pop(0)

        wanted = waiting * seconds / (settings.batch_size * 60)
        rows.append(
            {
                "minute": minute,
                "arrived": arrived,
                "processed": round(succeeded),
                "waiting": round(sum(n for _, n in queue)),
                "oldest_s": round((minute - queue[0][0] + 1) * 60) if queue else 0,
                "batch_s": seconds,
                "concurrency_used": min(settings.reserved_concurrency, math.ceil(wanted * deliveries)),
                "at_limit": waiting > polled_capacity / deliveries,
                "write_throttled": round(max(0.0, attempted - writable)) if not timed_out else 0,
                "errors": round(failed),
                "duplicates": round(duplicates),
                "dead": round(dead),
            }
        )
    return rows


def totals(rows: list[dict]) -> dict:
    return {
        "peak_oldest_s": max(r["oldest_s"] for r in rows),
        "peak_waiting": max(r["waiting"] for r in rows),
        "duplicates": rows[-1]["duplicates"],
        "dead": rows[-1]["dead"],
    }


def healthy(rows: list[dict], late_after_s: int = 300) -> bool:
    t = totals(rows)
    return t["peak_oldest_s"] <= late_after_s and t["duplicates"] == 0 and t["dead"] == 0
