"""Simulated apply: the new version misbehaves and the chosen strategy responds."""

from __future__ import annotations

from .rules import Review

THRESHOLD = 2.0


def drill(r: Review) -> list[dict]:
    def step(t: str, what: str, errors: float) -> dict:
        return {"t": t, "what": what, "error_rate": errors, "alarm": errors > THRESHOLD}

    if r.strategy in ("bluegreen", "alias"):
        return [step("0:00", "New version gets 10% of traffic", 0.3), step("1:00", "Errors climb on the new version", 4.8),
                step("1:30", "Datadog monitor alarms; traffic goes back to the old version", 4.8), step("2:00", "Errors back to normal. 90% of requests never saw the fault", 0.3)]
    if r.strategy == "snapshot":
        return [step("0:00", "Snapshot taken", 0.2), step("2:00", "Change applied off peak; database fails over", 3.1),
                step("3:00", "Latency monitor alarms; previous setting restored", 3.1), step("9:00", "Healthy again, no data lost", 0.2)]
    if r.strategy == "parallel":
        return [step("0:00", "New resource created beside the old one", 0.2), step("1:00", "Traffic moved; some requests fail", 3.6),
                step("1:20", "Monitor alarms; traffic pointed back at the old resource", 3.6), step("2:00", "Healthy again", 0.2)]
    return [step("0:00", "Change applied", 0.2), step("1:00", "Problem noticed", 2.7), step("4:00", "Commit reverted and re-applied", 0.2)]
