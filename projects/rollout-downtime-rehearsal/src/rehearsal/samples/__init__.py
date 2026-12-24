"""Five invented pull requests against an invented GitOps repository."""

from functools import cache
from pathlib import Path

HERE = Path(__file__).parent
# Share of the daily peak by hour, US Central: quiet nights, a steep climb when customers start work.
SHAPE = [4, 3, 3, 4, 7, 18, 42, 78, 100, 97, 90, 82, 74, 72, 68, 60, 48, 36, 27, 20, 14, 10, 7, 5]


def _traffic(peak: int) -> list[float]:
    return [round(peak * share / 100) for share in SHAPE]


def _facts(peak: int, **facts) -> dict:
    return {"traffic": _traffic(peak), "propagation_s": 5, "accept_failed": 100, **facts}


READYZ = """            httpGet: { path: /readyz, port: 8080 }
            periodSeconds: 5
"""
EAGER_LIVENESS = """          livenessProbe:
            httpGet: { path: /healthz, port: 8080 }
            initialDelaySeconds: 10
            periodSeconds: 5
"""

PULL_REQUESTS = [
    {
        "id": "load-board-api",
        "number": 412,
        "title": "Bump load-board-api to 4.18.0",
        "changes": [("load-board-api:4.17.2", "load-board-api:4.18.0")],
        "facts": _facts(
            1400,
            rps_per_pod=160,
            pull_s=6,
            boot_s=38,
            warm_s=23,
            cold_percent=20,
            warm_path="/readyz",
            db_pool=10,
            db_max=400,
            db_other=60,
            accept_failed=300,
        ),
    },
    {
        "id": "carrier-offers",
        "number": 418,
        "title": "Restart hung carrier-offers pods sooner",
        "changes": [(READYZ, READYZ + EAGER_LIVENESS)],
        "facts": _facts(
            700, rps_per_pod=200, pull_s=5, boot_s=45, warm_s=10, cold_percent=30, warm_path="/readyz", accept_failed=50
        ),
    },
    {
        "id": "payment-webhooks",
        "number": 421,
        "title": "Cut payment-webhooks deploy time in half",
        "changes": [("      maxSurge: 1\n", '      maxSurge: "100%"\n')],
        "facts": _facts(300, rps_per_pod=80, pull_s=4, boot_s=9, db_pool=20, db_max=200, db_other=40, accept_failed=0),
    },
    {
        "id": "title-documents",
        "number": 425,
        "title": "Allow title exports of up to 90 seconds",
        "changes": [
            ('value: "30"', 'value: "90"'),
            ("title-documents:0.31.0", "title-documents:0.32.0"),
        ],
        "facts": _facts(60, rps_per_pod=40, pull_s=4, boot_s=6, slow_s=90, slow_percent=4, accept_failed=5),
    },
    {
        "id": "tracking-events",
        "number": 427,
        "title": "Bump tracking-events to 7.3.0",
        "changes": [("tracking-events:7.2.1", "tracking-events:7.3.0")],
        "facts": _facts(900, rps_per_pod=220, pull_s=4, boot_s=12, warm_s=8, cold_percent=40, warm_path="/readyz"),
    },
]


@cache
def samples() -> list[dict]:
    out = []
    for pr in PULL_REQUESTS:
        live = (HERE / f"{pr['id']}.yaml").read_text()
        proposed = live
        for old, new in pr["changes"]:
            if proposed.count(old) != 1:
                raise ValueError(f"{pr['id']}: the change must match once: {old!r}")
            proposed = proposed.replace(old, new)
        log = HERE / f"{pr['id']}.log"
        out.append(
            {
                "id": pr["id"],
                "number": pr["number"],
                "title": pr["title"],
                "live": live,
                "proposed": proposed,
                "facts": pr["facts"],
                "boot_log": log.read_text() if log.exists() else "",
            }
        )
    return out
