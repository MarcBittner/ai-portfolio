"""Five invented client systems, four engineers and eleven changes, dated from the coming Monday."""
from datetime import date, timedelta

from .model import Week


def monday(today: date) -> date:
    """Today when it is a Monday, else the next one, so that no planned day has passed."""
    return today + timedelta(days=-today.weekday() % 7)


def week(start: date) -> Week:
    def day(n):
        return start + timedelta(days=n)

    def client(cid, name, slo, days, notice, **more):
        return {"id": cid, "name": name, "slo": slo, "window_days": days, "notice_days": notice, **more}

    def change(cid, client, title, rank, due, downtime, hours, **more):
        back = {"exploited": 14, "high": 30, "moderate": 90, "low": 180}.get(rank, 0)
        return {"id": cid, "client": client, "title": title, "rank": rank, "downtime": downtime, "hours": hours,
                "date": None if due is None else day(due - back), **more}

    return Week.model_validate({
        "start": start,
        "clients": [
            client("claims", "Claims portal", 99.9, [1, 3], 1),
            client("grants", "Grants intake", 99.95, [2], 2),
            client("vault", "Evidence vault", 99.9, [0, 1, 2, 3], 2, freeze_from=day(7), freeze_to=day(10)),
            client("records", "Field records", 99.5, [5, 6], 3),
            client("benefits", "Benefits API", 99.9, [1, 2, 3], 1, planned_counts=False),
        ],
        "engineers": [
            {"id": "a", "name": "Engineer A", "hours": [14, 22], "access": ["claims", "grants", "benefits"]},
            {"id": "b", "name": "Engineer B", "hours": [12, 16], "access": ["vault", "records"]},
            {"id": "c", "name": "Engineer C", "hours": [16, 16], "access": ["claims", "records", "benefits"]},
            {"id": "d", "name": "Engineer D", "hours": [18, 18], "access": ["benefits"]},
        ],
        "changes": [
            change("K1", "claims", "VPN gateway: patch for a flaw in active use", "exploited", 6, 14, 6),
            change("K2", "claims", "Database minor version", "high", 8, 9, 5, shares_restart=True),
            change("K3", "claims", "Load balancer TLS library", "moderate", 9, 6, 3, shares_restart=True),
            change("K4", "grants", "Kernel update on the intake nodes", "high", 6, 11, 6),
            change("K5", "grants", "New upload form", "promised", 9, 3, 4),
            change("K6", "vault", "Object store firmware", "high", 10, 16, 8),
            change("K7", "vault", "Audit log agent", "high", 9, 4, 6),
            change("K8", "records", "Container base images", "moderate", 12, 30, 7),
            change("K9", "benefits", "Token service library", "exploited", 5, 20, 8),
            change("K10", "benefits", "Move jobs off the shared queue", "reliability", None, 10, 9, prevents=18),
            change("K11", "vault", "Second DNS resolver", "reliability", None, 2, 5, prevents=12),
        ],
        "incidents": [
            {"client": "claims", "date": day(-23), "minutes": 21, "note": "Certificate expired"},
            {"client": "claims", "date": day(-9), "minutes": 6, "note": "Connection pool exhausted"},
            {"client": "grants", "date": day(-12), "minutes": 5, "note": "Bad config push"},
            {"client": "vault", "date": day(-16), "minutes": 7, "note": "Node lost its disk"},
            {"client": "records", "date": day(-5), "minutes": 48, "note": "Region network fault"},
        ],
    })
