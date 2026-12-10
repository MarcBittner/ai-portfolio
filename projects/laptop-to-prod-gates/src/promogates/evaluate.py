"""Labelled breakages: each case damages the clean service and names the gate that must catch it."""

from __future__ import annotations

import sys

from . import engine, samples

P = "helm/values-prod.yaml"
S = "helm/values-staging.yaml"


def _sub(path: str, old: str, new: str):
    def apply(files):
        assert old in files[path], (path, old)
        files[path] = files[path].replace(old, new, 1)
    return apply


def _worker(extra: str):
    def apply(files):
        files["service.yaml"] = files["service.yaml"].replace("kind: api", f"kind: worker\n{extra}")
    return apply


CASES = [
    ("clean service", None, lambda f: None),
    ("healthy worker", None, _worker("consumer:\n  deadLetterQueue: dlq\n  idempotencyKey: event_id\n")),
    ("comment in requirements", None, _sub("requirements.txt", "fastapi==0.115.6", "# web\nfastapi==0.115.6  # api")),
    ("vault reference", None, _sub(P, "ssm:/prod/care-plan-api/database-url", "vault:secret/care-plan#db")),
    ("old Python on laptop", "toolchain", _sub(".python-version", "3.12", "3.10")),
    ("old Python in CI", "toolchain", _sub("ci.yaml", "'3.12'", "'3.11'")),
    ("unpinned dependency", "pinned-deps", _sub("requirements.txt", "pydantic==2.10.4", "pydantic>=2")),
    ("password in values", "secrets", _sub(P, "ssm:/prod/care-plan-api/database-url", "postgresql://u:p@db/x")),
    ("setting only in prod", "config-parity", _sub(P, "  LOG_LEVEL: info\n", "  LOG_LEVEL: info\n  NEW_FLAG: 'on'\n")),
    ("setting missing on laptop", "config-parity", _sub(".env.example", "LOG_LEVEL=debug\n", "")),
    ("moving tag", "same-image", _sub(S, f"@{samples.DIGEST}", ":latest")),
    ("rebuilt for prod", "same-image", _sub(P, samples.DIGEST, "sha256:000000000000")),
    ("no memory limit", "k8s-baseline", _sub(P, "    memory: 512Mi\n", "")),
    ("one prod replica", "k8s-baseline", _sub(P, "replicas: 3", "replicas: 1")),
    ("no readiness probe", "k8s-baseline", _sub(S, "readinessProbe:\n  path: /health/ready\n", "")),
    ("no dead-letter queue", "event-safety", _worker("consumer:\n  idempotencyKey: event_id\n")),
    ("no idempotency key", "event-safety", _worker("consumer:\n  deadLetterQueue: dlq\n")),
    ("wrong Datadog env", "observability", _sub(P, "  env: prod\n", "  env: staging\n")),
    ("no monitors", "observability", _sub("service.yaml", "monitors:\n  - error_rate\n  - p95_latency\n", "")),
]


def evaluate() -> dict:
    rows = []
    for name, expected, damage in CASES:
        files = samples.clean()
        damage(files)
        failed = [g["id"] for g in engine.run(files, "prod")["gates"] if not g["passed"]]
        rows.append({"case": name, "expected": expected or "pass", "got": ", ".join(failed) or "pass",
                     "ok": failed == ([expected] if expected else [])})
    broken = [r for r in rows if r["expected"] != "pass"]
    healthy = [r for r in rows if r["expected"] == "pass"]
    return {"rows": rows, "caught": sum(r["ok"] for r in broken), "broken": len(broken),
            "left_alone": sum(r["ok"] for r in healthy), "healthy": len(healthy), "passed": all(r["ok"] for r in rows)}


def main() -> int:
    result = evaluate()
    for r in result["rows"]:
        print(f"{'ok  ' if r['ok'] else 'MISS'} {r['case']}: expected {r['expected']}, got {r['got']}")
    print(f"breakages caught {result['caught']}/{result['broken']}, healthy left alone {result['left_alone']}/{result['healthy']}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
