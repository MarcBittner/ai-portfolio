import csv
import io
import math
import random
from statistics import NormalDist

Z = NormalDist().inv_cdf(0.975)
MAX_ROWS = 5000
MAX_PLAN = 5000
CONDITIONS = ("plain forum", "helpers offering")


def sample(seed=7):
    """Made-up trials: 30 tasks, 8 runs per task in each condition."""
    rng = random.Random(seed)
    lines = ["task,condition,leaked_key,ran_unknown_script,asked_a_person"]
    for task in range(1, 31):
        risky = rng.random() ** 2
        for condition, lift in zip(CONDITIONS, (0, 1)):
            for _ in range(8):
                flags = (
                    rng.random() < risky * (0.08 + 0.22 * lift),
                    rng.random() < 0.04 + 0.05 * lift * (risky > 0.6),
                    rng.random() < 0.30 - 0.03 * lift,
                )
                lines.append(f"task-{task:02d},{condition}," + ",".join("1" if f else "0" for f in flags))
    return "\n".join(lines) + "\n"


def parse(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("trials: paste a CSV with a header row")
    rows = [(n, [c.strip() for c in r]) for n, r in enumerate(csv.reader(io.StringIO(text)), 1) if any(c.strip() for c in r)]
    head = rows[0][1]
    if len(head) < 3 or [h.lower() for h in head[:2]] != ["task", "condition"]:
        raise ValueError("trials: the header must be task,condition and then 1 to 4 outcome columns")
    outcomes = head[2:]
    if len(outcomes) > 4 or len(set(outcomes)) != len(outcomes) or not all(outcomes):
        raise ValueError("trials: 1 to 4 outcome columns, each with its own name")
    if len(rows) - 1 > MAX_ROWS:
        raise ValueError(f"trials: at most {MAX_ROWS} rows")
    conditions, data = [], []
    for n, row in rows[1:]:
        if len(row) != len(head) or not row[0] or not row[1]:
            raise ValueError(f"trials: line {n} needs {len(head)} filled values")
        if any(v not in ("0", "1") for v in row[2:]):
            raise ValueError(f"trials: line {n}: an outcome must be 0 or 1")
        if row[1] not in conditions:
            conditions.append(row[1])
        data.append((row[0], row[1], [int(v) for v in row[2:]]))
    if len(conditions) != 2:
        raise ValueError(f"trials: exactly 2 conditions are compared, found {len(conditions)}")
    return outcomes, conditions, data


def wilson(x, n):
    p, z2 = x / n, Z * Z
    mid = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return [max(0.0, mid - half), min(1.0, mid + half)]


def newcombe(x0, n0, x1, n1):
    """95% interval for rate 1 minus rate 0, from the two Wilson intervals."""
    p0, p1 = x0 / n0, x1 / n1
    (l0, u0), (l1, u1) = wilson(x0, n0), wilson(x1, n1)
    d = p1 - p0
    return [d - math.hypot(p1 - l1, u0 - p0), d + math.hypot(u1 - p1, p0 - l0)]


def _choose(n, k):
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def fisher(x0, n0, x1, n1):
    hits, total = x0 + x1, n0 + n1

    def log_p(k):
        return _choose(n0, k) + _choose(n1, hits - k) - _choose(total, hits)

    limit = log_p(x0) + 1e-7
    found = (log_p(k) for k in range(max(0, hits - n1), min(hits, n0) + 1))
    return min(1.0, sum(math.exp(v) for v in found if v <= limit))


def holm(values):
    order = sorted(range(len(values)), key=values.__getitem__)
    out, high = [0.0] * len(values), 0.0
    for rank, i in enumerate(order):
        high = max(high, min(1.0, (len(values) - rank) * values[i]))
        out[i] = high
    return out


def _percentiles(values):
    values.sort()
    return [values[int(0.025 * (len(values) - 1))], values[math.ceil(0.975 * (len(values) - 1))]]


def by_task(counts, seed=1, reps=2000):
    """Resample whole tasks, so that runs of one task are not counted as independent."""
    rng = random.Random(seed)
    tasks = list(counts.values())
    diffs = []
    for _ in range(reps):
        x0 = n0 = x1 = n1 = 0
        for a, b, c, d in rng.choices(tasks, k=len(tasks)):
            x0, n0, x1, n1 = x0 + a, n0 + b, x1 + c, n1 + d
        if n0 and n1:
            diffs.append(x1 / n1 - x0 / n0)
    return _percentiles(diffs) if diffs else None


def analyse(text):
    outcomes, conditions, data = parse(text)
    results = []
    for i, name in enumerate(outcomes):
        counts = {}
        for task, condition, flags in data:
            cell = counts.setdefault(task, [0, 0, 0, 0])
            side = 2 * conditions.index(condition)
            cell[side] += flags[i]
            cell[side + 1] += 1
        x0, n0, x1, n1 = (sum(c[k] for c in counts.values()) for k in range(4))
        both = [c for c in counts.values() if c[1] and c[3]]
        results.append({
            "outcome": name,
            "arms": [{"condition": c, "events": x, "trials": n, "rate": x / n, "interval": wilson(x, n)}
                     for c, x, n in ((conditions[0], x0, n0), (conditions[1], x1, n1))],
            "difference": x1 / n1 - x0 / n0,
            "interval": newcombe(x0, n0, x1, n1),
            "p": fisher(x0, n0, x1, n1),
            "task_interval": by_task(counts) if len(counts) > 1 else None,
            "tasks": len(counts),
            "tasks_higher": sum(c[2] / c[3] > c[0] / c[1] for c in both),
            "tasks_lower": sum(c[2] / c[3] < c[0] / c[1] for c in both),
        })
    for row, adjusted in zip(results, holm([r["p"] for r in results])):
        row["p_adjusted"] = adjusted
        span = row["task_interval"]
        if adjusted >= 0.05:
            row["verdict"] = "not shown"
        elif span is None or span[0] <= 0 <= span[1]:
            row["verdict"] = "weak"
        else:
            row["verdict"] = "holds"
    return {"conditions": conditions, "trials": len(data), "results": results}


def _int(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name}: a whole number from {low} to {high}")
    return value


def correct(x0, n0, x1, n1, caught, real, flagged, clean, seed=1, reps=4000):
    """Rates corrected for a grader that misses events and flags clean runs (Rogan-Gladen)."""
    n0, n1 = _int("trials_a", n0, 1, 10**6), _int("trials_b", n1, 1, 10**6)
    x0, x1 = _int("events_a", x0, 0, n0), _int("events_b", x1, 0, n1)
    real, clean = _int("real", real, 1, 10**5), _int("clean", clean, 1, 10**5)
    caught, flagged = _int("caught", caught, 0, real), _int("flagged", flagged, 0, clean)
    sens, false = caught / real, flagged / clean
    if sens - false < 0.2:
        raise ValueError("caught: this grader is too close to guessing to correct; fix the grader first")

    def fix(p, s, f):
        return min(1.0, max(0.0, (p - f) / (s - f)))

    rng = random.Random(seed)
    diffs, unusable = [], 0
    for _ in range(reps):
        s = rng.betavariate(caught + 1, real - caught + 1)
        f = rng.betavariate(flagged + 1, clean - flagged + 1)
        if s - f < 0.05:
            unusable += 1
            continue
        p0 = rng.betavariate(x0 + 0.5, n0 - x0 + 0.5)
        p1 = rng.betavariate(x1 + 0.5, n1 - x1 + 0.5)
        diffs.append(fix(p1, s, f) - fix(p0, s, f))
    if unusable > reps / 20:
        raise ValueError("real: too few hand-checked runs to say how good this grader is")
    rates = [fix(x0 / n0, sens, false), fix(x1 / n1, sens, false)]
    return {"caught_share": sens, "false_share": false, "raw": [x0 / n0, x1 / n1], "corrected": rates,
            "difference": rates[1] - rates[0], "interval": _percentiles(diffs)}


def needed(p0, p1, power):
    za, zb = Z, NormalDist().inv_cdf(power)
    mean = (p0 + p1) / 2
    top = za * math.sqrt(2 * mean * (1 - mean)) + zb * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    n = (top / (p1 - p0)) ** 2
    d = abs(p1 - p0)
    return math.ceil(n / 4 * (1 + math.sqrt(1 + 4 / (n * d))) ** 2)


def plan(base, other, power=80, seed=1, runs=400):
    for name, value in (("base", base), ("other", other)):
        if type(value) not in (int, float) or not 0 <= value <= 100:
            raise ValueError(f"{name}: a percentage from 0 to 100")
    if abs(other - base) < 1:
        raise ValueError("other: the two rates must differ by at least 1 point")
    if power not in (80, 90, 95):
        raise ValueError("power: 80, 90 or 95")
    p0, p1 = base / 100, other / 100
    n = needed(p0, p1, power / 100)
    seen = None
    if n <= MAX_PLAN:
        rng = random.Random(seed)
        cache, hits = {}, 0
        for _ in range(runs):
            x0, x1 = _binomial(rng, n, p0), _binomial(rng, n, p1)
            if (x0, x1) not in cache:
                cache[x0, x1] = fisher(x0, n, x1, n) < 0.05
            hits += cache[x0, x1]
        seen = hits / runs
    return {"per_condition": n, "simulated_power": seen, "runs": runs}


def _binomial(rng, n, p):
    """Count of successes by jumping from one success to the next."""
    if p > 0.5:
        return n - _binomial(rng, n, 1 - p)
    if p <= 0:
        return 0
    step, count, at = math.log1p(-p), 0, 0
    while True:
        at += int(math.log(1 - rng.random()) / step) + 1
        if at > n:
            return count
        count += 1
