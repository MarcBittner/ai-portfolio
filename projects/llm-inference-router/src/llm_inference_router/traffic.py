"""Synthetic enterprise request stream shaped like a telemetry pipeline's AI workload."""

from __future__ import annotations

from .providers import unit

SYSTEM = "You are an assistant embedded in a data pipeline product. Be precise and brief."

TEMPLATES = (
    (
        "Classify the severity of this alert: {x}",
        ("disk 91% on host web-{n}", "p99 latency 4.2s on checkout", "cert expires in 3 days on api-{n}"),
    ),
    (
        "Extract the source IP, user and action from this log line: {x}",
        (
            "2026-01-0{n}T10:11 src=10.0.{n}.4 user=svc-ingest action=DENY",
            "ts={n} client=172.16.{n}.9 uid=ops action=LOGIN",
        ),
    ),
    (
        "Summarize this incident report for the on-call channel: {x}",
        (
            "Queue lag grew on partition {n} after a deploy; consumers restarted and drained in 14 minutes.",
            "Search nodes {n} and {n}+1 ran out of heap during a reindex; traffic was shifted.",
        ),
    ),
    ("Write a function that drops events whose field {x} is empty", ("host", "trace_id", "user_agent")),
    (
        "Explain why routing events by tenant before parsing can reduce egress cost: {x}",
        ("assume 40% of events are dropped downstream", "assume three destinations with different retention"),
    ),
)
WEIGHTS = (0.35, 0.2, 0.15, 0.1, 0.2)


def stream(n: int = 40, seed: int = 1) -> list[dict]:
    out = []
    for i in range(n):
        u = unit("traffic", seed, i)
        acc, idx = 0.0, len(TEMPLATES) - 1
        for k, w in enumerate(WEIGHTS):
            acc += w
            if u < acc:
                idx = k
                break
        tpl, xs = TEMPLATES[idx]
        x = xs[int(unit("x", seed, i) * len(xs)) % len(xs)].replace("{n}", str(int(unit("n", seed, i) * 9) + 1))
        out.append({"system": SYSTEM, "prompt": tpl.replace("{x}", x)})
    return out


SAMPLES = (
    {"label": "Classify an alert", "prompt": "Classify the severity of this alert: disk 91% on host web-3"},
    {
        "label": "Extract fields from a log line",
        "prompt": "Extract the source IP, user and action from this log line: ts=7 client=172.16.7.9 uid=ops action=LOGIN",
    },
    {
        "label": "Summarize an incident",
        "prompt": "Summarize this incident report for the on-call channel: Queue lag grew on partition 4 after a deploy; consumers restarted and drained in 14 minutes.",
    },
    {"label": "Write pipeline code", "prompt": "Write a function that drops events whose field trace_id is empty"},
    {
        "label": "Reason about cost",
        "prompt": "Explain why routing events by tenant before parsing can reduce egress cost: assume 40% of events are dropped downstream",
    },
    {
        "label": "Policy violation (card number)",
        "prompt": "Summarize this ticket: customer paid with card 4111 1111 1111 1111 and was charged twice",
    },
)
