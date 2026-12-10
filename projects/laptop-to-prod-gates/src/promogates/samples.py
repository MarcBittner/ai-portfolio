"""Synthetic home-care services. DIGEST stands for the image CI built."""

from __future__ import annotations

DIGEST = "sha256:9f2c4e1ab7d3"


def _values(env: str, name: str, extra_env: str, replicas: int, probe: bool = True) -> str:
    probe_text = "readinessProbe:\n  path: /health/ready\n" if probe else ""
    return (f"image:\n  ref: registry.local/{name}@{DIGEST}\nreplicas: {replicas}\n"
            f"resources:\n  limits:\n    cpu: 500m\n    memory: 512Mi\n{probe_text}"
            f"env:\n{extra_env}datadog:\n  service: {name}\n  env: {env}\n  version: '1.4.0'\n")


def _service(name: str, kind: str, extra: str) -> dict[str, str]:
    env_lines = {e: f"  DATABASE_URL: ssm:/{e}/{name}/database-url\n  LOG_LEVEL: info\n" for e in ("dev", "staging", "prod")}
    files = {
        "service.yaml": f"name: {name}\nkind: {kind}\n{extra}monitors:\n  - error_rate\n  - p95_latency\n",
        ".python-version": "3.12\n",
        "Dockerfile": "FROM python:3.12-slim\nCOPY . /app\nRUN pip install -r /app/requirements.txt\n",
        "ci.yaml": "steps:\n  - uses: actions/setup-python@v5\n    with:\n      python-version: '3.12'\n  - run: promogates check . --to prod\n",
        "requirements.txt": "fastapi==0.115.6\npydantic==2.10.4\nsqlalchemy==2.0.36\n",
        ".env.example": "DATABASE_URL=postgresql://localhost/dev\nLOG_LEVEL=debug\n",
    }
    for env in env_lines:
        files[f"helm/values-{env}.yaml"] = _values(env, name, env_lines[env], 3 if env == "prod" else 1, kind == "api")
    return files


def clean() -> dict[str, str]:
    return _service("care-plan-api", "api", "")


def messy_api() -> dict[str, str]:
    f = _service("visit-scheduler-api", "api", "")
    f[".python-version"] = "3.10\n"
    f["requirements.txt"] = "fastapi==0.115.6\npydantic>=2\nsqlalchemy==2.0.36\n"
    p = "helm/values-prod.yaml"
    f[p] = f[p].replace("ssm:/prod/visit-scheduler-api/database-url", "postgresql://app:example-only@db.internal/visits")
    f[p] = f[p].replace("replicas: 3", "replicas: 1").replace("  LOG_LEVEL: info\n", "  LOG_LEVEL: info\n  VISIT_REMINDER_HOURS: '24'\n")
    return f


def worker() -> dict[str, str]:
    f = _service("shift-event-worker", "worker", "consumer:\n  queue: shift-changes\n")
    p = "helm/values-staging.yaml"
    f[p] = f[p].replace(f"@{DIGEST}", ":latest")
    f["helm/values-prod.yaml"] = f["helm/values-prod.yaml"].replace("  version: '1.4.0'\n", "")
    return f


SAMPLES = {
    "visit-scheduler": ("Visit scheduler API (works on my machine)", messy_api),
    "shift-events": ("Shift change event worker", worker),
    "care-plan": ("Care plan API (on the standard path)", clean),
}
