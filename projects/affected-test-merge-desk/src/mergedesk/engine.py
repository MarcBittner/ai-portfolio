"""Plan one change to an invented monorepo: what it reaches, which tests run, which are cached, and may it merge."""
import hashlib

TARGETS = {
    "lib/config": [], "lib/auth": ["lib/config"], "lib/money": [], "lib/queue": ["lib/config"],
    "svc/billing": ["lib/money", "lib/auth", "lib/queue"], "svc/gateway": ["lib/auth", "lib/config"],
    "svc/worker": ["lib/queue"], "web/console": [],
}
# test name -> (targets it depends on, seconds)
TESTS = {
    "config_unit": (["lib/config"], 35), "auth_unit": (["lib/auth"], 80), "money_unit": (["lib/money"], 25),
    "queue_unit": (["lib/queue"], 110), "billing_unit": (["svc/billing"], 140),
    "billing_invoice_it": (["svc/billing"], 320), "gateway_unit": (["svc/gateway"], 95),
    "gateway_routes_it": (["svc/gateway"], 260), "worker_unit": (["svc/worker"], 70),
    "worker_retry_it": (["svc/worker", "lib/queue"], 240), "console_unit": (["web/console"], 150),
    "console_browser_it": (["web/console"], 410),
}
# file -> (target or None, label)
FILES = {
    "docs/runbook.md": (None, "Runbook wording"),
    "web/console/table.ts": ("web/console", "Console table"),
    "lib/money/rounding.py": ("lib/money", "Money rounding (has a bug)"),
    "lib/queue/backoff.py": ("lib/queue", "Queue retry backoff"),
    "lib/config/loader.py": ("lib/config", "Config loader"),
    "svc/gateway/routes.py": ("svc/gateway", "Gateway routes"),
    "ci/pipeline.yml": (None, "CI pipeline definition"),
    "deploy/prod.tf": (None, "Production infrastructure"),
}
PROTECTED = ("ci/", "deploy/")
BREAKS = {"lib/money/rounding.py": "billing_invoice_it"}
# Recorded results on unchanged inputs: the same input fingerprint, passed (1) and failed (0).
HISTORY = {name: [1] * 20 for name in TESTS}
HISTORY["worker_retry_it"] = [1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1]
ASKS = {
    "mirror": ("Download from the package mirror", True, "read only, inside the build network"),
    "internet": ("Open internet access", False, "a sandbox gets no route out"),
    "secret": ("Production deploy key", False, "no agent sandbox ever holds it"),
}
SETUP_SECONDS = 40


def closure(target):
    seen, todo = set(), [target]
    while todo:
        t = todo.pop()
        if t not in seen:
            seen.add(t)
            todo += TARGETS[t]
    return seen


def fingerprint(test, edited):
    inputs = sorted(set().union(*(closure(t) for t in TESTS[test][0])))
    text = test + "|" + "|".join(t + (":new" if t in edited else ":main") for t in inputs)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def flaky_tests():
    return {name for name, runs in HISTORY.items() if 0 in runs and 1 in runs}


def shard(tests, count):
    bins = [{"seconds": 0, "tests": []} for _ in range(count)]
    for name in sorted(tests, key=lambda n: (-TESTS[n][1], n)):
        b = min(bins, key=lambda x: x["seconds"])
        b["tests"].append(name)
        b["seconds"] += TESTS[name][1]
    return [b for b in bins if b["tests"]]


def plan(files, author="engineer", shards=4, select=True, cache=True, asks=()):
    files = sorted(set(files))
    unknown = [f for f in files if f not in FILES] + [a for a in asks if a not in ASKS]
    if unknown:
        raise ValueError(f"unknown: {unknown[0]}")
    edited = {FILES[f][0] for f in files if FILES[f][0]}
    affected = {t for t in TARGETS if closure(t) & edited}
    pipeline = any(f.startswith("ci/") for f in files)
    if not select or pipeline:
        chosen = list(TESTS)
    else:
        chosen = [n for n, (deps, _) in TESTS.items() if affected & set(deps)]
    on_main = {fingerprint(n, set()) for n in TESTS}
    hits = [n for n in chosen if cache and not pipeline and fingerprint(n, edited) in on_main]
    run = [n for n in chosen if n not in hits]
    bins = shard(run, shards)
    broken = {BREAKS[f] for f in files if f in BREAKS}
    flaky = flaky_tests()
    rows = []
    for name, (deps, seconds) in TESTS.items():
        reached = sorted(set().union(*(closure(t) for t in deps)) & edited)
        if name in hits:
            state, why = "cached", "inputs unchanged: result reused from main"
        elif name not in run:
            state, why = "skipped", "no edited code reaches it"
        else:
            why = "depends on " + ", ".join(reached) if reached else "full run"
            state = "failed" if name in broken else "passed"
            if name in flaky:
                state, why = "quarantined", f"failed {HISTORY[name].count(0)} of {len(HISTORY[name])} runs on identical inputs; runs, does not block"
        rows.append({"test": name, "state": state, "seconds": seconds, "why": why, "key": fingerprint(name, edited)})
    failed = [r["test"] for r in rows if r["state"] == "failed"]
    access = [{"ask": ASKS[a][0], "allowed": ASKS[a][1], "why": ASKS[a][2]} for a in ASKS if a in asks] if author == "agent" else []
    reasons = [f"{n} fails with this change" for n in failed]
    protected = [f for f in files if f.startswith(PROTECTED)]
    holds = [f"an agent edited {f}: a person must approve" for f in protected] if author == "agent" else []
    holds += [f"agent was refused: {a['ask'].lower()}; a person should read why it asked" for a in access if not a["allowed"]]
    if not files:
        verdict, reasons = "NOTHING TO MERGE", ["no file is edited"]
    elif failed:
        verdict = "BLOCKED"
    elif holds:
        verdict, reasons = "WAITS FOR A PERSON", holds
    else:
        verdict, reasons = "MAY MERGE", ["every required test passed or was already proven"]
    full = SETUP_SECONDS + max(b["seconds"] for b in shard(list(TESTS), shards))
    return {
        "verdict": verdict, "reasons": reasons, "affected": sorted(affected), "tests": rows, "shards": bins,
        "wall_seconds": SETUP_SECONDS + max(b["seconds"] for b in bins) if bins else 0,
        "full_wall_seconds": full, "counts": {"run": len(run), "cached": len(hits), "skipped": len(TESTS) - len(chosen)},
        "access": access,
    }
