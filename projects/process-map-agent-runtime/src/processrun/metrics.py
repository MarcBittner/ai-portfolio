"""Prometheus text format, computed from the run store."""

from __future__ import annotations

import json
import resource

from .store import Store

BUCKETS = (0.25, 0.5, 1.0, 2.0, 5.0, 15.0)


def render(store: Store) -> str:
    q = store._all
    out = ["# TYPE agent_runs_total counter"]
    out += [f'agent_runs_total{{status="{r["status"]}"}} {r["n"]}'
            for r in q("SELECT status, COUNT(*) n FROM runs GROUP BY status")]
    restarts = q("SELECT COALESCE(SUM(restarts), 0) n FROM runs")[0]["n"]
    replayed = q("SELECT COUNT(*) n FROM spans WHERE status='replayed'")[0]["n"]
    blocked = sum(json.loads(r["line"])["msg"] == "duplicate write blocked" for r in q("SELECT line FROM logs"))
    fallback = sum(json.loads(r["line"])["msg"] == "using rule extraction" for r in q("SELECT line FROM logs"))
    for name, value in (("agent_worker_restarts_total", restarts), ("agent_steps_restored_total", replayed),
                        ("agent_duplicate_writes_blocked_total", blocked), ("agent_model_fallbacks_total", fallback)):
        out += [f"# TYPE {name} counter", f"{name} {value}"]
    out.append("# TYPE agent_step_duration_seconds histogram")
    steps: dict[str, list[float]] = {}
    for r in q("SELECT step, end - start d FROM spans WHERE status='ok'"):
        steps.setdefault(r["step"], []).append(r["d"])
    for step, times in sorted(steps.items()):
        for le in BUCKETS:
            out.append(f'agent_step_duration_seconds_bucket{{step="{step}",le="{le}"}} {sum(t <= le for t in times)}')
        out.append(f'agent_step_duration_seconds_bucket{{step="{step}",le="+Inf"}} {len(times)}')
        out.append(f'agent_step_duration_seconds_sum{{step="{step}"}} {sum(times):.3f}')
        out.append(f'agent_step_duration_seconds_count{{step="{step}"}} {len(times)}')
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    child = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024
    out += ["# TYPE agent_peak_memory_bytes gauge", f'agent_peak_memory_bytes{{process="api"}} {rss}',
            f'agent_peak_memory_bytes{{process="worker"}} {child}']
    return "\n".join(out) + "\n"
