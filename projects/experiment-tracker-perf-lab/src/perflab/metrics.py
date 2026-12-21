"""Prometheus text exposition of the latest benchmark runs (hand-written; no client library)."""

BUCKETS = (0.1, 0.25, 0.5, 1, 2.5, 5, 10, 25, 50, 100)


def exposition(runs: dict[str, list[float]]) -> str:
    lines = [
        "# HELP perflab_op_duration_ms Latency of benchmark operations by code variant.",
        "# TYPE perflab_op_duration_ms histogram",
    ]
    for variant, lat in sorted(runs.items()):
        for b in BUCKETS:
            n = sum(1 for x in lat if x <= b)
            lines.append(f'perflab_op_duration_ms_bucket{{variant="{variant}",le="{b}"}} {n}')
        lines.append(f'perflab_op_duration_ms_bucket{{variant="{variant}",le="+Inf"}} {len(lat)}')
        lines.append(f'perflab_op_duration_ms_sum{{variant="{variant}"}} {sum(lat):.3f}')
        lines.append(f'perflab_op_duration_ms_count{{variant="{variant}"}} {len(lat)}')
    return "\n".join(lines) + "\n"
