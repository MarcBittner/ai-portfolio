"""After the incident: what happened when, which alert would have said so, and the note for the review."""

from __future__ import annotations

from datetime import UTC, datetime
from statistics import median


def clock(t: float) -> str:
    return datetime.fromtimestamp(t, UTC).strftime("%H:%M")


def first_run(flags: list[bool], length: int) -> int | None:
    """Index at which a condition has been true for `length` rows in a row."""
    run = 0
    for i, flag in enumerate(flags):
        run = run + 1 if flag else 0
        if run >= length:
            return i
    return None


def useful_share(row: dict) -> float | None:
    total = row["useful"] + row["late"]
    return row["useful"] / total if total > 0 else None


def timeline(minutes: list[dict]) -> list[dict]:
    out = []
    most = max(r["gpus"] for r in minutes)
    # With jobs waiting, a GPU that finishes none is missing and not idle.
    short = [r["depth"] >= max(1, r["gpus"]) and r["gpus"] <= 0.85 * most for r in minutes]
    gone = first_run(short, 2)
    if gone is not None:
        i = gone - 1
        out.append((minutes[i]["t"], f"Only {minutes[i]['gpus']} of {most} GPUs finish jobs while work is waiting"))
        back = next((r for r in minutes[i + 1 :] if r["gpus"] > 0.85 * most), None)
        if back:
            out.append((back["t"], f"{back['gpus']} GPUs are working again"))
    base = median(r["fresh"] for r in minutes[:5])
    jump = first_run([base > 0 and r["fresh"] >= 1.5 * base and r["fresh"] - base > 10 for r in minutes], 2)
    if jump is not None:
        r = minutes[jump]
        out.append((minutes[jump - 1]["t"], f"New jobs jump from {base:.0f} to {r['fresh']} a minute"))
    wasted = next((r for r in minutes if r["late"] > r["useful"]), None)
    if wasted:
        out.append((wasted["t"], "Most GPU time now goes to jobs whose caller has left"))
    out.append((minutes[-1]["t"], f"{minutes[-1]['depth']:,} jobs in the queue"))
    return [{"t": t, "at": clock(t), "text": text} for t, text in sorted(out)]


def alerts(minutes: list[dict], depth_over: int, share_under: float, for_min: int) -> list[dict]:
    depth = first_run([r["depth"] > depth_over for r in minutes], for_min)
    shares = [useful_share(r) for r in minutes]
    useful = first_run([s is not None and s < share_under for s in shares], for_min)
    return [
        {"id": "QueueDeep", "at": clock(minutes[depth]["t"]) if depth is not None else None},
        {"id": "GpuWorkForNobody", "at": clock(minutes[useful]["t"]) if useful is not None else None},
    ]


def rules_yaml(depth_over: int, share_under: float, for_min: int) -> str:
    return f"""groups:
  - name: gpu-queue
    rules:
      - alert: QueueDeep
        expr: rabbitmq_queue_messages_ready{{queue="inference.jobs"}} > {depth_over}
        for: {for_min}m
        labels: {{severity: ticket}}
        annotations:
          summary: "{{{{ $value }}}} jobs are waiting. On its own this is work, not an outage."
      - alert: GpuWorkForNobody
        # The worker adds each job's GPU seconds here, outcome="in_time" or "late" against x-deadline.
        expr: |
          sum(rate(gpu_job_seconds_total{{outcome="in_time"}}[1m]))
            / sum(rate(gpu_job_seconds_total[1m])) < {share_under:g}
        for: {for_min}m
        labels: {{severity: page}}
        annotations:
          summary: "Only {{{{ $value | humanizePercentage }}}} of GPU time reaches a caller who is still there."
"""


def note(case: dict, view: dict, opts: dict, fired: list[dict]) -> str:
    chosen = next(r for r in opts["rows"] if r["id"] == opts["pick"])
    wait = next(r for r in opts["rows"] if r["id"] == "wait")
    story = [(e["at"], e["text"]) for e in view["timeline"]]
    story[-1:-1] = [(a["at"], f"{a['id']} would have fired") for a in fired if a["at"]]
    story.sort(key=lambda e: e[0])
    lines = [
        f"# Incident note: {case['title']}",
        "",
        "Written from the queue dump and the job log. The outcomes are model results, not measurements.",
        "",
        "## What happened (UTC)",
        "",
        *[f"- {at} {text}" for at, text in story],
        "",
        "## Why the queue did or did not clear",
        "",
        f"{view['headline']} {view['explain']}",
        "",
        "## Way out",
        "",
        f"**{chosen['title']}.** {opts['because']}",
        "",
        f"Waiting: {wait['bad']:,} callers without an answer in {opts['minutes']} minutes.",
        "",
        "## Follow-ups, each needs an owner and a date",
        "",
    ]
    if view["has_sync"]:
        lines += [
            "- Gateway: set `expiration` on each job with a caller on the line, to timeout minus GPU time.",
            "- Gateway: limit retries to a share of first attempts.",
        ]
    if view["has_sync"] and view["has_webhook"]:
        lines.append(
            "- Queues: give webhook jobs their own queue, so they do not wait in front of callers on the line."
        )
    lines.append("- Alerting: page on GPU time spent for nobody. Keep queue depth as a ticket.")
    if view["copies"]:
        lines.append("- API: refuse a second webhook job with the key of one that still waits.")
    return "\n".join(lines) + "\n"
