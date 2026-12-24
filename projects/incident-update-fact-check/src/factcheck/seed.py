"""Invented incidents. Times are minutes after midnight UTC on a demo clock that only moves when something happens."""

START = 14 * 60 + 40
CADENCE = {1: 30, 2: 60, 3: 120}


def _inc(**kw):
    base = {"legal_signoff": None, "pending": None, "readings": [], "in_place": ""}
    base.update(kw)
    return base


def _sent(at: int, text: str) -> dict:
    return {"audience": "status_page", "at": at, "text": text}


def fresh_state() -> dict:
    api = _inc(
        id="api", sev=1, title="API requests failing in US East", service="API requests", region="US East",
        phase="mitigating", started=13 * 60 + 48, peak=31, error_now=6, baseline=0.5, data="ruled_out",
        cause={"text": "a database failover that left stale connections", "status": "suspected",
               "keywords": ["failover", "stale connection", "database"]},
        terms=["api requests"], room="Database on-call, API on-call, Support lead",
        readings=[{"error_now": 22, "note": "Errors are climbing again"}],
        draft=("API requests: the issue is now resolved. It was caused by a database failover. "
               "Only 5% of requests in US East were affected."),
        sources={"phase": "Incident commander, 14:21", "started": "Error monitor, first alert",
                 "region": "Error monitor, by region", "peak": "Error monitor, 13:57",
                 "error_now": "Error monitor, 14:38", "cause": "Database on-call, 14:31, not tested yet",
                 "data": "Security, 14:25"},
        published=[_sent(14 * 60 + 2, "We are investigating errors on API requests in US East. Next update by 14:32 UTC.")])
    export = _inc(
        id="export", sev=2, title="Export downloads may have shown another workspace's file", service="Export downloads",
        region="all regions", phase="mitigating", started=13 * 60 + 20, peak=4, error_now=0, baseline=0.1, data="open",
        cause={"text": "a cache key that did not include the workspace", "status": "suspected",
               "keywords": ["cache"]},
        terms=["export download"], room="Product on-call, Security, Legal",
        in_place="Downloads are switched off for now",
        draft="Export downloads are switched off. No customer data was exposed. Next update by 15:30 UTC.",
        sources={"phase": "Incident commander, 13:50", "started": "Support, first customer report",
                 "region": "Error monitor, by region", "peak": "Error monitor, 13:41", "error_now": "Error monitor, 14:38",
                 "cause": "Product on-call, 14:10, not tested yet", "data": "Security, 14:30, still reading access logs",
                 "in_place": "Product on-call, 13:48"},
        published=[_sent(13 * 60 + 55, "Export downloads are switched off while we look into a problem. "
                                       "Next update by 14:55 UTC.")])
    webhook = _inc(
        id="webhook", sev=3, title="Webhook delivery delayed", service="Webhook delivery", region="EU West",
        phase="monitoring", started=12 * 60 + 55, peak=40, error_now=8, baseline=1, data="ruled_out",
        cause={"text": "a queue worker pool that was sized too small", "status": "confirmed",
               "keywords": ["queue", "worker"]},
        terms=["webhook"], room="Platform on-call",
        draft="Webhook delivery is recovering. API requests in US East may also be slow. Next update by 16:30 UTC.",
        sources={"phase": "Incident commander, 14:05", "started": "Delivery monitor, first alert",
                 "region": "Delivery monitor, by region", "peak": "Delivery monitor, 13:10",
                 "error_now": "Delivery monitor, 14:35", "cause": "Platform on-call, 13:58, shown by a load test",
                 "data": "Security, 13:40"},
        published=[_sent(13 * 60 + 30, "Webhook delivery is delayed in EU West. Next update by 15:30 UTC.")])
    return {"now": START, "incidents": {i["id"]: i for i in (api, export, webhook)}}
