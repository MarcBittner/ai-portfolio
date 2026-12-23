"""Deterministic models of the three fictional systems. No clock, no randomness."""

import re

import yaml

MAX_BYTES = 20_000


class BadFiles(ValueError):
    pass


def load(files: dict, name: str) -> dict:
    text = files.get(name, "")
    if len(text) > MAX_BYTES:
        raise BadFiles(f"{name} is larger than {MAX_BYTES} bytes")
    # Aliases allow exponential expansion.
    if re.search(r"(?m)(^|[\s\[{,:-])\*[A-Za-z0-9_]", text):
        raise BadFiles(f"{name}: YAML aliases are not accepted")
    try:
        doc = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError) as exc:
        raise BadFiles(f"{name} is not valid YAML: {str(exc)[:200]}") from None
    if doc is None:
        return {}
    if not isinstance(doc, dict):
        raise BadFiles(f"{name} must be a mapping")
    return doc


def get(doc, *path, default=None):
    for key in path:
        if isinstance(key, int):
            if not isinstance(doc, list) or len(doc) <= key:
                return default
        elif not isinstance(doc, dict) or key not in doc:
            return default
        doc = doc[key]
    return doc


def number(value, name: str, low: float = 0, high: float = 100_000) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise BadFiles(f"{name} must be a number, got {value!r}") from None
    if not low <= n <= high:
        raise BadFiles(f"{name} must be between {low:g} and {high:g}")
    return n


def mib(value, name: str) -> float | None:
    if value is None:
        return None
    m = re.fullmatch(r"\s*(\d+)\s*(Mi|Gi)\s*", str(value))
    if not m:
        raise BadFiles(f"{name} must look like 512Mi or 1Gi")
    return float(m[1]) * (1024 if m[2] == "Gi" else 1)


def minutes(value) -> int:
    m = re.fullmatch(r"\s*(\d+)\s*(s|m)?\s*", str(value or 0))
    if not m:
        raise BadFiles("for: must look like 5m")
    return int(m[1]) // 60 if m[2] == "s" else int(m[1])


def alert_rules(doc: dict) -> list[dict]:
    rules = []
    groups = doc.get("groups") or []
    if not isinstance(groups, list):
        raise BadFiles("groups must be a list")
    for group in groups:
        for rule in get(group, "rules", default=[]) or []:
            expr = str(get(rule, "expr", default=""))
            m = re.fullmatch(r"\s*([A-Za-z_][\w:]*)\s*(>=|<=|>|<)\s*(\d+(?:\.\d+)?)\s*", expr)
            if not m:
                raise BadFiles(f"expr must be 'metric > number', got {expr!r}")
            rules.append(
                {
                    "alert": str(get(rule, "alert", default="")),
                    "metric": m[1],
                    "op": m[2],
                    "value": float(m[3]),
                    "for": minutes(get(rule, "for")),
                    "severity": get(rule, "labels", "severity"),
                    "runbook": get(rule, "annotations", "runbook"),
                }
            )
    return rules


def first_firing(rule: dict, series: list[float]) -> int | None:
    ops = {">": float.__gt__, "<": float.__lt__, ">=": float.__ge__, "<=": float.__le__}
    held = 0
    for t, v in enumerate(series):
        held = held + 1 if ops[rule["op"]](float(v), rule["value"]) else 0
        if held > rule["for"]:
            return t
    return None


def cache_world(files: dict) -> dict:
    """60 minutes of a parcel lookup service with an in-process cache."""
    dep = load(files, "deployment.yaml")
    rules = alert_rules(load(files, "alerts.yaml"))
    replicas = int(number(get(dep, "spec", "replicas", default=1), "spec.replicas", 0, 50))
    container = get(dep, "spec", "template", "spec", "containers", 0, default={})
    limit = mib(get(container, "resources", "limits", "memory"), "limits.memory")
    env = {e.get("name"): e.get("value") for e in get(container, "env", default=[]) or [] if isinstance(e, dict)}
    cache_max = number(env.get("CACHE_MAX_MB", 0), "CACHE_MAX_MB", 0, 8192)
    quota = 3072
    scheduled = replicas if limit is None else min(replicas, int(quota // max(limit, 1)))

    pods = [{"cache": 0.0, "down": 0} for _ in range(scheduled)]
    ooms, restarts, errors, db_load, peak = [], [], [], [], 0.0
    for t in range(60):
        rps = 1500.0 if 20 <= t < 45 else 600.0
        up = [p for p in pods if p["down"] == 0]
        share = rps / len(up) if up else 0.0
        killed = 0
        for p in pods:
            if p["down"]:
                p["down"] -= 1
                continue
            p["cache"] = min(cache_max, p["cache"] + 40)
            used = 180 + p["cache"] + 0.2 * share
            peak = max(peak, used)
            if limit is not None and used > limit:
                ooms.append({"minute": t, "used": round(used), "limit": round(limit)})
                p.update(cache=0.0, down=3)
                killed += 1
        warm = sum(p["cache"] for p in up) / len(up) if up else 0.0
        db = rps * (1 - min(0.9, warm / 256 * 0.9))
        served = min(rps, 600.0 * (len(up) - killed))
        failed = rps - served
        if t >= 8 and db > 400:
            failed = min(rps, failed + (db - 400))
        errors.append(round(failed / rps, 4))
        db_load.append(round(db))
        restarts.append(killed)
    window = [float(sum(restarts[max(0, t - 9) : t + 1])) for t in range(60)]
    series = {"parcel:error_ratio": errors, "parcel:restarts_10m": window}
    fired = {r["alert"]: first_firing(r, series.get(r["metric"], [])) for r in rules}
    return {
        "replicas": replicas,
        "scheduled": scheduled,
        "limit": limit,
        "quota": quota,
        "peak": round(peak),
        "ooms": ooms,
        "errors": errors,
        "db": db_load,
        "rules": rules,
        "fired": fired,
    }


def rollout_world(files: dict) -> dict:
    """One release of a label printing API at a steady 1000 requests per second."""
    dep = load(files, "deployment.yaml")
    spec = dep.get("spec") or {}
    replicas = int(number(get(spec, "replicas", default=1), "spec.replicas", 0, 50))
    surge = int(number(get(spec, "strategy", "rollingUpdate", "maxSurge", default=1), "maxSurge", 0, 50))
    unavailable = int(
        number(get(spec, "strategy", "rollingUpdate", "maxUnavailable", default=1), "maxUnavailable", 0, 50)
    )
    pod = get(spec, "template", "spec", default={})
    c = get(pod, "containers", 0, default={})
    image = str(get(c, "image", default=""))
    probe = bool(get(c, "readinessProbe", "httpGet", "path") == "/ready")
    stop = get(c, "lifecycle", "preStop", "exec", "command", default=[])
    sleep = re.search(r"\bsleep\s+(\d+)", " ".join(map(str, stop)) if isinstance(stop, list) else "")
    sleep_s = int(sleep[1]) if sleep else 0
    grace = number(get(pod, "terminationGracePeriodSeconds", default=30), "terminationGracePeriodSeconds", 0, 600)
    paused = bool(spec.get("paused"))
    if surge == 0 and unavailable == 0:
        raise BadFiles("maxSurge and maxUnavailable cannot both be 0")

    rps, per_pod, warmup = 1000.0, 300.0, 40
    old, new, done = replicas, [], 0
    failed: dict[str, float] = {}
    peak_pods, finished = replicas, None

    def fail(reason: str, n: float):
        if n > 0:
            failed[reason] = failed.get(reason, 0.0) + n

    shipping = not paused and not image.endswith(":2.6")
    for tick in range(0, 1200, 10):
        if shipping and old:
            room = max(0, replicas + surge - old - len(new))
            new += [tick] * min(room, replicas - len(new))
            ready = sum(1 for born in new if tick - born >= warmup)
            can_stop = max(0, old + ready - (replicas - unavailable))
            if not probe:
                can_stop = max(0, old + len(new) - (replicas - unavailable))
            stopping = min(old, can_stop)
            if stopping:
                old -= stopping
                share = rps / max(1, replicas)
                if sleep_s < 5:
                    fail("sent to a pod that was already shutting down", stopping * share * (5 - sleep_s))
                if grace < sleep_s + 8:
                    fail("in-flight request cut off by the kill", stopping * share * min(8, sleep_s + 8 - grace))
        ready = sum(1 for born in new if tick - born >= warmup)
        routed = old + (ready if probe else len(new))
        warming = 0 if probe else len(new) - ready
        if routed == 0:
            fail("no pod to send it to", rps * 10)
        else:
            fail("sent to a pod that had not finished starting", rps * 10 * warming / routed)
            serving = old + ready
            fail("over capacity", max(0.0, rps * (1 - warming / routed) - serving * per_pod) * 10)
        peak_pods = max(peak_pods, old + len(new))
        if shipping and finished is None and old == 0 and ready == replicas:
            finished = tick
        done = tick
        if finished is not None or (not shipping and tick >= 60):
            break
    return {
        "replicas": replicas,
        "failed": {k: round(v) for k, v in failed.items()},
        "finished": finished,
        "ran": done,
        "shipped": shipping and old == 0,
        "image": image,
        "healthy_at_end": (old + sum(1 for b in new if done - b >= warmup)) >= replicas > 0,
        "peak_pods": peak_pods,
    }


def _series(base: float, *spans) -> list[float]:
    out = [base] * 60
    for start, end, value in spans:
        out[start:end] = [value] * (end - start)
    return out


RECORDINGS = {
    "deploy blip": (False, _series(0.002, (20, 22, 0.06))),
    "one-minute spike": (False, _series(0.002, (33, 34, 0.2))),
    "database outage": (True, _series(0.002, (10, 60, 0.3))),
    "slow burn": (True, _series(0.002, (10, 60, 0.03))),
}


def paging_world(files: dict) -> dict:
    """Replay four recorded hours of checkout error ratio against the alert file."""
    rules = [r for r in alert_rules(load(files, "alerts.yaml")) if r["metric"] == "checkout:error_ratio"]
    paged = {}
    for name, (_, series) in RECORDINGS.items():
        hits = [first_firing(r, series) for r in rules if r["severity"] == "page"]
        hits = [h for h in hits if h is not None]
        paged[name] = min(hits) if hits else None
    return {"rules": rules, "paged": paged}
