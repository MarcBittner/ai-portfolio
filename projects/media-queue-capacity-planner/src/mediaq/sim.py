"""A day of a render queue and its autoscaled worker pods, in 10 second steps."""

import math
from collections import deque

STEP = 10
STEPS = 86400 // STEP
ON_DEMAND = 0.75  # invented price per pod-hour
SPOT_FACTOR = 0.35
RECLAIM_HOUR = 19
SCALE_DOWN_AFTER = 300

# share of the peak rate for each hour of the day
PROFILES = {
    "evening": [.15, .1, .08, .08, .1, .15, .2, .3, .45, .55, .6, .6, .65, .6, .55, .55, .6, .7, .85, 1, .95, .7, .45, .25],
    "launch": [.2, .15, .1, .1, .12, .15, .2, .25, .3, .35, .35, .35, .4, .35, 1, .9, .7, .5, .45, .4, .4, .35, .3, .25],
    "steady": [.6, .6, .55, .55, .55, .6, .65, .75, .85, .95, 1, 1, .95, 1, 1, .95, .9, .85, .8, .8, .75, .7, .65, .6],
}


def simulate(s: dict) -> dict:
    profile = PROFILES[s["profile"]]
    service = max(1, round(s["job_seconds"] / STEP))
    start_delay = math.ceil(s["pod_start_seconds"] / STEP)
    per_pod, low, high = s["jobs_per_pod"], s["min_pods"], s["max_pods"]
    queue: deque = deque()  # [arrival step, jobs]
    running: deque = deque()  # [finish step, jobs, arrival step]
    ready, pending, busy, carry = low, deque(), 0, 0.0
    waits: dict = {}
    pod_seconds, backlog_total, surplus_since = 0, 0, None
    jobs = reclaimed_pods = redone = duplicates = 0
    over_age = over_backlog = age_pages = backlog_pages = 0
    peak_backlog = peak_pods = capped_steps = 0
    series, bucket = [], 0
    for t in range(STEPS):
        carry += profile[t * STEP // 3600] * s["peak_jobs_per_hour"] * STEP / 3600
        arrived, carry = int(carry), carry - int(carry)
        if arrived:
            queue.append([t, arrived])
            backlog_total += arrived
            jobs += arrived
        while pending and pending[0][0] <= t:
            ready += pending.popleft()[1]
        while running and running[0][0] <= t:
            busy -= running.popleft()[1]

        if t == RECLAIM_HOUR * 3600 // STEP and s["spot_percent"]:
            lost = min(ready, round(ready * s["spot_percent"] / 100 * s["reclaim_percent"] / 100))
            reclaimed_pods, ready = lost, ready - lost
            excess = busy - ready * per_pod
            while excess > 0 and running:
                finish, n, born = running.pop()
                take = min(n, excess)
                if n > take:
                    running.append([finish, n - take, born])
                queue.appendleft([born, take])
                busy, excess = busy - take, excess - take
                backlog_total, redone = backlog_total + take, redone + take

        free = ready * per_pod - busy
        while free > 0 and queue:
            born, n = queue[0]
            take = min(n, free)
            if take == n:
                queue.popleft()
            else:
                queue[0][1] = n - take
            waits[(t - born) * STEP] = waits.get((t - born) * STEP, 0) + take
            running.append([t + service, take, born])
            if s["job_seconds"] > s["visibility_timeout_seconds"]:
                duplicates += take
            free, busy, backlog_total = free - take, busy + take, backlog_total - take

        wanted = math.ceil((backlog_total + busy) / s["target_jobs_per_pod"])
        desired = max(low, min(high, wanted))
        total = ready + sum(n for _, n in pending)
        if wanted > high:
            capped_steps += 1
        if desired > total:
            pending.append((t + start_delay, desired - total))
            surplus_since = None
        elif desired < total:
            surplus_since = t if surplus_since is None else surplus_since
            if (t - surplus_since) * STEP >= SCALE_DOWN_AFTER:
                idle = ready - math.ceil(busy / per_pod)
                ready -= max(0, min(idle, total - desired))
        else:
            surplus_since = None

        age = (t - queue[0][0]) * STEP if queue else 0
        over_age = over_age + 1 if age > s["wait_goal_seconds"] else 0
        over_backlog = over_backlog + 1 if backlog_total > 50 else 0
        age_pages += over_age * STEP == 300
        backlog_pages += over_backlog == 1

        total = ready + sum(n for _, n in pending)
        pod_seconds += total * STEP
        peak_backlog, peak_pods = max(peak_backlog, backlog_total), max(peak_pods, total)
        bucket = max(bucket, backlog_total)
        if t % (600 // STEP) == 600 // STEP - 1:
            series.append({"hour": round(t * STEP / 3600, 2), "backlog": bucket, "pods": total, "oldest": age})
            bucket = 0

    # jobs never started count as waiting until midnight
    for born, n in queue:
        w = (STEPS - born) * STEP
        waits[w] = waits.get(w, 0) + n
    starts = sum(waits.values())
    seen, p95 = 0, 0
    for w in sorted(waits):
        seen += waits[w]
        p95 = w
        if seen >= 0.95 * starts:
            break
    spot = s["spot_percent"] / 100
    hourly = ON_DEMAND * (1 - spot + spot * SPOT_FACTOR)
    month = pod_seconds / 3600 * hourly * 30
    return {
        "jobs": jobs, "starts": starts, "p95_wait_seconds": p95, "monthly_cost": round(month), "cost_per_1000_jobs": round(month / 30 / max(1, jobs) * 1000, 2),
        "peak_backlog": peak_backlog, "peak_pods": peak_pods, "capped_minutes": capped_steps * STEP // 60,
        "reclaimed_pods": reclaimed_pods, "jobs_redone": redone, "duplicate_deliveries": duplicates,
        "pages_backlog_alert": backlog_pages, "pages_age_alert": age_pages, "series": series,
    }


def times(n: int) -> str:
    return "once" if n == 1 else f"{n} times"


def findings(s: dict, r: dict) -> list[dict]:
    out = []

    def add(ok, title, text):
        out.append({"ok": ok, "title": title, "text": text})

    goal = s["wait_goal_seconds"]
    add(r["p95_wait_seconds"] <= goal, "Wait goal", f"95 of 100 jobs start within {r['p95_wait_seconds']} s; the goal is {goal} s.")
    add(r["monthly_cost"] <= s["monthly_budget"], "Budget", f"${r['monthly_cost']:,} a month against a budget of ${s['monthly_budget']:,}.")
    add(s["visibility_timeout_seconds"] >= s["job_seconds"], "Queue visibility timeout",
        "Longer than a job, so a job in progress stays hidden." if s["visibility_timeout_seconds"] >= s["job_seconds"]
        else f"Shorter than a job: {r['duplicate_deliveries']:,} jobs would be delivered again while still running, unless workers extend it.")
    add(s["spot_percent"] <= 70, "Spot share", f"{s['spot_percent']}% spot. At {RECLAIM_HOUR}:00 the day takes back {r['reclaimed_pods']} pods and {r['jobs_redone']} jobs start over.")
    add(r["capped_minutes"] == 0, "Pod ceiling", "Never reached." if not r["capped_minutes"] else f"The scaler wanted more than {s['max_pods']} pods for {r['capped_minutes']} minutes.")
    add(r["pages_age_alert"] == 0, "Alerting",
        f"Paging on 'oldest job older than the goal for 5 minutes' wakes someone {times(r['pages_age_alert'])}; paging on 'more than 50 jobs waiting' wakes them {times(r['pages_backlog_alert'])}.")
    return out


def cheapest(s: dict) -> dict | None:
    """Cheapest of a fixed grid that meets the wait goal; spot stays at 70% or less."""
    best = None
    lows = sorted({min(n, s["max_pods"]) for n in (0, 1, 2, 4, 8, 16)})
    targets = sorted({max(1, round(s["jobs_per_pod"] * f)) for f in (0.5, 1, 1.5, 2, 4)})
    for low in lows:
        for target in targets:
            for spot in (0, 50, 70):
                c = {**s, "min_pods": low, "target_jobs_per_pod": target, "spot_percent": spot}
                r = simulate(c)
                if r["p95_wait_seconds"] <= s["wait_goal_seconds"] and (best is None or r["monthly_cost"] < best[1]):
                    best = (c, r["monthly_cost"])
    return None if best is None else {k: best[0][k] for k in ("min_pods", "target_jobs_per_pod", "spot_percent")}


def keda_yaml(s: dict) -> str:
    return f"""apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: render-worker
spec:
  scaleTargetRef:
    name: render-worker
  minReplicaCount: {s['min_pods']}
  maxReplicaCount: {s['max_pods']}
  advanced:
    horizontalPodAutoscalerConfig:
      behavior:
        scaleDown:
          stabilizationWindowSeconds: {SCALE_DOWN_AFTER}
  triggers:
    - type: aws-sqs-queue
      metadata:
        queueURL: ${{RENDER_QUEUE_URL}}
        queueLength: "{s['target_jobs_per_pod']}"
        scaleOnInFlight: "true"
        awsRegion: us-east-1
        identityOwner: operator
"""


def terraform(s: dict) -> str:
    od = math.ceil(s["max_pods"] * (100 - s["spot_percent"]) / 100)
    groups = [("on_demand", "ON_DEMAND", od), ("spot", "SPOT", s["max_pods"] - od)]
    text = f"""resource "aws_sqs_queue" "render_dead" {{
  name = "render-dead"
}}

resource "aws_sqs_queue" "render" {{
  name                       = "render"
  visibility_timeout_seconds = {max(s['visibility_timeout_seconds'], 2 * s['job_seconds'])}
  redrive_policy = jsonencode({{
    deadLetterTargetArn = aws_sqs_queue.render_dead.arn
    maxReceiveCount     = 5
  }})
}}
"""
    for name, kind, size in groups:
        if size:
            text += f"""
# one pod per node assumed
resource "aws_eks_node_group" "{name}" {{
  cluster_name    = var.cluster_name
  node_group_name = "render-{name.replace('_', '-')}"
  node_role_arn   = var.node_role_arn
  subnet_ids      = var.subnet_ids
  capacity_type   = "{kind}"
  instance_types  = var.instance_types

  scaling_config {{
    min_size     = 0
    desired_size = 0
    max_size     = {size}
  }}
}}
"""
    return text
