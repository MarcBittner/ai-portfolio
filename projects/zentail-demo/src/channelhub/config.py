from __future__ import annotations

import os


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set (the demo needs PostgreSQL)")
    return url


def adapters_url() -> str:
    return os.environ.get("ADAPTERS_URL", "http://127.0.0.1:9100").rstrip("/")


def webhook_secret() -> str:
    return os.environ.get("WEBHOOK_SECRET", "demo-webhook-secret-synthetic")


def worker_enabled() -> bool:
    return os.environ.get("CHANNELHUB_WORKER", "1") != "0"


def gateway_url() -> str | None:
    return os.environ.get("LLM_GATEWAY_URL") or None


PUBLISH_SLO_MS = 15000
PUBLISH_SLO_OBJECTIVE = 99.0
MAX_SESSIONS = 300
SESSION_TTL_MINUTES = 90
