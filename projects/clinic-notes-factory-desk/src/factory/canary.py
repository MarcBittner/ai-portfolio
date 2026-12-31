"""A small share of made-up traffic on the change, minute by minute, with the rule that sends it back."""

from factory import world

LIMIT_PERCENT = 5.0
MIN_JOBS = 10
MINUTES = 40


def fails(image, number):
    minutes = world.RECORDING_MINUTES[(number - 1) % len(world.RECORDING_MINUTES)]
    # Release 42 has a made-up fault: it cannot finish a recording over 20 minutes.
    return (image == "note-worker:42" and minutes > 20) or number % 200 == 0


def watch(image, share):
    rows, jobs, errors = [], 0, 0
    for minute in range(1, MINUTES + 1):
        total = world.ARRIVALS_PER_MINUTE * share * minute // 100
        errors += sum(fails(image, n) for n in range(jobs + 1, total + 1))
        jobs = total
        rate = round(100 * errors / jobs, 1) if jobs else 0.0
        rows.append({"minute": minute, "jobs": jobs, "errors": errors, "error_percent": rate})
        if jobs >= MIN_JOBS and rate > LIMIT_PERCENT:
            return {"status": "over the limit", "rows": rows, "limit_percent": LIMIT_PERCENT, "min_jobs": MIN_JOBS}
    return {"status": "stayed under the limit", "rows": rows, "limit_percent": LIMIT_PERCENT, "min_jobs": MIN_JOBS}
