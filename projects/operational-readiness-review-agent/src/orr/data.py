"""Synthetic dossiers for six internal services of a managed-Postgres platform, plus past postmortems. All fictional."""

from __future__ import annotations

import copy

SECTIONS = ("Impact", "Diagnose", "Mitigate", "Escalate", "Rollback")


def runbook(title: str, missing: tuple[str, ...] = (), extra: str = "") -> str:
    body = {
        "Impact": f"{title}: customers see failed or slow requests.",
        "Diagnose": "Check the error ratio and p99 panels, then the deploy and config annotations for the last 30 minutes.",
        "Mitigate": "Apply the mitigation named in the alert annotation; confirm the error ratio is falling.",
        "Escalate": "Page the service owner after 15 minutes without improvement.",
        "Rollback": "Revert to the previous release with the deploy tool and confirm health.",
    }
    return "\n".join(f"## {s}\n{body[s]}" for s in SECTIONS if s not in missing) + extra


def _alert(name, kind="symptom", page=True, for_min=5, fired=6, actioned=5, runbook=None, routed=True):
    return {"name": name, "kind": kind, "page": page, "for_min": for_min, "fired_30d": fired,
            "actioned_30d": actioned, "runbook": runbook if runbook is not None else name, "routed": routed}


GOOD = {
    "tier": 1, "tenancy": "multi", "deps": [],
    "telemetry": {"signals": ["rate", "errors", "latency", "saturation"], "tenant_labels": True, "tracing": "full",
                  "dashboard": True, "sli_defined": True, "change_events": True},
    "alerts": [],
    "oncall": {"rotation_size": 6, "escalation_path": True, "paging_tested_days": 60},
    "runbooks": {}, "runbooks_drilled_days": 90,
    "capacity": {"peak_util_pct": 52, "load_test_days_ago": 40, "autoscaling": True, "scaling_limit_known": True, "quota_per_tenant": True},
    "degradation": {"timeouts": True, "backoff_retries": True, "breaker_deps": [], "load_shedding": True,
                    "tenant_isolation": True, "failure_injection_days_ago": 90, "rollout": "full"},
}


def _svc(base: dict, **over) -> dict:
    s = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(s.get(k), dict):
            s[k].update(v)
        else:
            s[k] = v
    return s


SERVICES: dict[str, dict] = {}


def _add(sid, name, summary, **over):
    s = _svc(GOOD, **over)
    s.update(id=sid, name=name, summary=summary)
    SERVICES[sid] = s


_add("connection-pooler", "Connection pooler", "Transaction-mode pooler in front of every tenant database. New service, first review.",
     deps=["tenant-postgres"],
     alerts=[_alert("PoolerErrorRatioHigh", for_min=5, fired=5, actioned=4), _alert("PoolerWaitP99High", fired=4, actioned=3),
             _alert("PoolerHostCpuHigh", kind="cause", page=False, fired=22, actioned=3, runbook="PoolerHostCpuHigh")],
     runbooks={"PoolerErrorRatioHigh": runbook("Pooler errors"), "PoolerWaitP99High": runbook("Pooler wait time"),
               "PoolerHostCpuHigh": runbook("Pooler host CPU")},
     telemetry={"sli_defined": True},
     capacity={"peak_util_pct": 68, "load_test_days_ago": 140},
     degradation={"load_shedding": False, "breaker_deps": ["tenant-postgres"]},
     slo={"total": 2_400_000_000, "good": 2_398_440_000, "lat_ok": 2_390_000_000, "lat_ms": 25, "journey": "a client connects and runs a query through the pooler"})

_add("backup-scheduler", "Backup scheduler", "Schedules base backups and WAL archiving for every tenant database.",
     tier=1, tenancy="multi", deps=["object-storage-api", "tenant-postgres"],
     alerts=[_alert("BackupFailureRatioHigh", fired=9, actioned=2), _alert("WalArchiveLagHigh", fired=12, actioned=2),
             _alert("BackupBurnFast", kind="burn", fired=1, actioned=1, runbook="BackupFailureRatioHigh")],
     runbooks={"BackupFailureRatioHigh": runbook("Backup failures", missing=("Rollback",)),
               "WalArchiveLagHigh": runbook("WAL archive lag", missing=("Rollback", "Escalate"))},
     degradation={"breaker_deps": ["tenant-postgres"], "failure_injection_days_ago": 250},
     slo={"total": 310_000_000, "good": 309_700_000, "lat_ok": 309_000_000, "lat_ms": 600000, "journey": "a scheduled backup completes within its window"})

_add("realtime-fanout", "Realtime fan-out", "Streams database change events to subscribed clients, shared by many tenants per node.",
     tier=1, deps=["tenant-postgres"],
     telemetry={"tenant_labels": False},
     alerts=[_alert("FanoutDeliveryErrorsHigh", fired=30, actioned=3), _alert("FanoutLagP99High", fired=18, actioned=2),
             _alert("FanoutBurnFast", kind="burn", fired=2, actioned=2, runbook="FanoutDeliveryErrorsHigh")],
     runbooks={"FanoutDeliveryErrorsHigh": runbook("Fan-out delivery errors"), "FanoutLagP99High": runbook("Fan-out lag")},
     capacity={"peak_util_pct": 58, "quota_per_tenant": False},
     degradation={"tenant_isolation": False, "breaker_deps": ["tenant-postgres"]},
     slo={"total": 5_200_000_000, "good": 5_190_900_000, "lat_ok": 5_150_000_000, "lat_ms": 500, "journey": "a change event reaches a subscribed client"})

_add("object-storage-api", "Object storage API", "S3-compatible API over the platform's object store. The most mature service in the set.",
     tier=1, deps=["tenant-postgres"],
     telemetry={"change_events": False},
     alerts=[_alert("StorageErrorRatioHigh", fired=3, actioned=3), _alert("StorageLatencyP99High", fired=4, actioned=3),
             _alert("StorageBurnFast", kind="burn", fired=1, actioned=1, runbook="StorageErrorRatioHigh")],
     runbooks={"StorageErrorRatioHigh": runbook("Storage errors"), "StorageLatencyP99High": runbook("Storage latency"),
               "StorageBurnFast": runbook("Storage budget burn")},
     runbooks_drilled_days=240,
     degradation={"breaker_deps": ["tenant-postgres"]},
     slo={"total": 3_900_000_000, "good": 3_898_900_000, "lat_ok": 3_890_000_000, "lat_ms": 300, "journey": "an object upload or download completes"})

_add("auth-token-service", "Auth token service", "Issues and validates session tokens for tenant applications; depends on an external identity provider.",
     tier=1, deps=["tenant-postgres", "identity-provider"],
     telemetry={"tracing": "partial"},
     alerts=[_alert("TokenErrorRatioHigh", fired=6, actioned=5), _alert("TokenIssueLatencyP99High", fired=5, actioned=4),
             _alert("TokenBurnFast", kind="burn", fired=1, actioned=1, runbook="TokenErrorRatioHigh")],
     runbooks={"TokenErrorRatioHigh": runbook("Token errors"), "TokenIssueLatencyP99High": runbook("Token latency")},
     degradation={"breaker_deps": ["tenant-postgres"], "failure_injection_days_ago": None, "rollout": "manual"},
     slo={"total": 1_800_000_000, "good": 1_798_800_000, "lat_ok": 1_790_000_000, "lat_ms": 120, "journey": "a sign-in returns a valid token"})

_add("edge-function-runtime", "Edge function runtime", "Runs customer functions close to users. Second-tier launch, still being sized.",
     tier=2, tenancy="multi", deps=["object-storage-api"],
     telemetry={"sli_defined": False},
     alerts=[_alert("RuntimeHostCpuHigh", kind="cause", fired=14, actioned=6), _alert("RuntimeColdStartsHigh", kind="cause", fired=8, actioned=3, runbook="RuntimeColdStartsHigh")],
     runbooks={"RuntimeHostCpuHigh": runbook("Runtime CPU"), "RuntimeColdStartsHigh": runbook("Cold starts")},
     runbooks_drilled_days=400,
     capacity={"peak_util_pct": 83, "load_test_days_ago": 25},
     degradation={"breaker_deps": ["object-storage-api"], "rollout": "full", "failure_injection_days_ago": 150},
     slo={"total": 880_000_000, "good": 875_900_000, "lat_ok": 860_000_000, "lat_ms": 400, "journey": "a function invocation returns"})

EXPECTED_FAILS = {
    "connection-pooler": {"ALT2": "fail", "DEG3": "fail", "CAP1": "partial", "CAP2": "partial"},
    "backup-scheduler": {"ALT4": "fail", "RUN2": "fail", "DEG2": "partial", "DEG5": "partial"},
    "realtime-fanout": {"OBS2": "fail", "ALT4": "fail", "CAP4": "fail", "DEG4": "fail"},
    "object-storage-api": {"OBS6": "fail", "RUN3": "partial"},
    "auth-token-service": {"OBS3": "partial", "DEG2": "partial", "DEG5": "fail", "DEG6": "partial"},
    "edge-function-runtime": {"OBS5": "fail", "ALT1": "fail", "ALT2": "fail", "ALT4": "partial", "RUN3": "fail", "CAP1": "fail"},
}

POSTMORTEMS = [
    {"id": "PM-01", "date": "2026-06-11", "services": ["connection-pooler"], "title": "Pooler saturated during a launch-day traffic spike",
     "tags": ["CAP2", "DEG3"],
     "text": "A customer launch tripled connection attempts. The pooler hit its connection ceiling because the last load test predated the new pool sizing, and with no load shedding every tenant on the pooler saw connection timeouts until we added nodes by hand.",
     "actions": [("Repeat the load test after every pool sizing change", "open"), ("Reject excess connection attempts early instead of queueing", "open")]},
    {"id": "PM-02", "date": "2026-06-30", "services": ["backup-scheduler"], "title": "Backups failed silently for 9 hours",
     "tags": ["ALT4", "RUN2"],
     "text": "The backup failure alert had fired so often without action that responders had learned to ignore it. When it paged for a real failure the runbook had no rollback or escalation section and the on-call engineer did not know whom to call. Alert noise hid a real failure.",
     "actions": [("Delete or tune the alerts that nobody acts on", "open"), ("Add escalation and rollback sections to the backup runbooks", "done")]},
    {"id": "PM-03", "date": "2026-07-09", "services": ["realtime-fanout"], "title": "One tenant's burst stalled fan-out for a whole node",
     "tags": ["DEG4", "CAP4", "OBS2"],
     "text": "A single tenant published a burst of change events. With no per-tenant quota and no isolation between tenants on a node, the noisy neighbour starved the others. Dashboards had no per-tenant label, so finding the offending tenant took forty minutes.",
     "actions": [("Per-tenant quota on subscriptions and event rate", "open"), ("Add a tenant label to the delivery metrics", "open")]},
    {"id": "PM-04", "date": "2026-07-22", "services": ["auth-token-service"], "title": "Bad release rolled back by hand after 38 minutes",
     "tags": ["DEG6", "DEG5"],
     "text": "A release raised token validation errors for every tenant. There was no canary and no automatic rollback; the release was reverted manually after a long search for the owner of the deploy tool. The failure path had never been exercised in a game day.",
     "actions": [("Canary the first 5 percent of traffic with automatic rollback", "open"), ("Run a rollback drill each quarter", "open")]},
    {"id": "PM-05", "date": "2026-08-03", "services": ["object-storage-api"], "title": "Config change caused errors; nobody saw the change",
     "tags": ["OBS6"],
     "text": "A limit in the storage gateway was lowered by a config push. The dashboards showed the error ratio climbing but no annotation for the config push, so the team looked at the last deploy first and lost half an hour. Change events were not on the dashboards.",
     "actions": [("Emit config pushes as dashboard annotations", "open")]},
    {"id": "PM-06", "date": "2026-08-15", "services": ["edge-function-runtime"], "title": "Customer-visible failures with no page",
     "tags": ["ALT1", "OBS5", "ALT2"],
     "text": "Function invocations failed for 11 percent of requests for two hours and nobody was paged. All alerts watched host causes such as CPU, none watched the customer-facing error ratio and no service level indicator or burn-rate alert existed. Customers reported the outage before we did.",
     "actions": [("Define an invocation success SLI and page on its burn rate", "open")]},
    {"id": "PM-07", "date": "2026-08-28", "services": ["backup-scheduler", "object-storage-api"], "title": "Storage outage broke every backup",
     "tags": ["DEG2"],
     "text": "The object store became unavailable. The backup scheduler kept retrying against it with no circuit breaker, filled its own queue and then failed backups for databases that had nothing to do with the outage. A circuit breaker on the storage dependency would have contained it.",
     "actions": [("Circuit breaker around the object store client", "open")]},
    {"id": "PM-08", "date": "2026-09-09", "services": ["connection-pooler"], "title": "Pooler paged on every deploy for a week",
     "tags": ["ALT4"],
     "text": "The pooler host CPU alert fired on each routine deploy and was acknowledged without action twenty times. The alert had no clear owner or action, which is alert fatigue rather than an incident, and it masked a real saturation page.",
     "actions": [("Make host CPU a ticket, not a page", "done")]},
    {"id": "PM-09", "date": "2026-09-21", "services": ["edge-function-runtime"], "title": "Runtime nodes ran out of headroom during a regional event",
     "tags": ["CAP1", "CAP2"],
     "text": "Peak utilisation was above 80 percent on ordinary days, so a regional traffic shift pushed nodes past capacity. There was no headroom to absorb the shift and the capacity model had not been tested under load for months.",
     "actions": [("Add nodes to restore headroom below 60 percent", "open"), ("Load test before each regional launch", "open")]},
    {"id": "PM-10", "date": "2026-10-04", "services": ["realtime-fanout"], "title": "Delivery error alert ignored; real outage lasted 50 minutes",
     "tags": ["ALT4", "RUN3"],
     "text": "The delivery errors alert paged thirty times in a month and was actioned three times. When a real outage hit, acknowledgement took twenty minutes and the runbook, last exercised more than a year ago, referred to tooling that no longer existed.",
     "actions": [("Drill the realtime runbooks", "open"), ("Retire the pages nobody acts on", "open")]},
    {"id": "PM-11", "date": "2026-10-18", "services": ["auth-token-service"], "title": "Identity provider outage took sign-in down",
     "tags": ["DEG2", "OBS3"],
     "text": "The external identity provider slowed down and the token service had no circuit breaker or cached fallback for it. Traces stopped at the service boundary, so the slow dependency was found only by guessing. Sign-ins failed for 25 minutes.",
     "actions": [("Circuit breaker and cached fallback for the identity provider", "open"), ("Propagate trace context across the provider call", "open")]},
    {"id": "PM-12", "date": "2026-11-02", "services": ["realtime-fanout", "connection-pooler"], "title": "Noisy tenant exhausted shared pooler and fan-out capacity",
     "tags": ["CAP4", "DEG4"],
     "text": "One tenant ran a runaway client loop. Without per-tenant quotas or bulkheads the load spread into the shared fan-out nodes and the pooler, and well-behaved tenants were rate limited alongside it.",
     "actions": [("Apply per-tenant quotas at the pooler and fan-out", "open")]},
]

CHECK_FIX = {
    "OBS2": "Label every request metric with the tenant so one tenant's behaviour is visible.",
    "OBS3": "Propagate trace context across every dependency call.",
    "OBS5": "Define an SLI for the customer journey before launch.",
    "OBS6": "Emit deploys and config pushes as events on every dashboard.",
    "ALT1": "Page on the customer-facing error ratio, not on host causes.",
    "ALT2": "Add multiwindow burn-rate alerts for each SLO.",
    "ALT4": "Delete or demote alerts that are not actioned at least half the time they fire.",
    "RUN2": "Lint runbooks in CI for the five required sections.",
    "RUN3": "Drill each paging runbook twice a year.",
    "CAP1": "Keep peak utilisation under 60 percent.",
    "CAP2": "Load test after every sizing change and before launches.",
    "CAP4": "Enforce per-tenant quotas.",
    "DEG2": "Wrap every dependency client in a circuit breaker with a fallback.",
    "DEG3": "Shed load early when saturated, protecting the highest-priority tenants.",
    "DEG4": "Isolate tenants with bulkheads or per-tenant concurrency limits.",
    "DEG5": "Run a failure-injection game day each half year.",
    "DEG6": "Roll out to a canary slice with automatic rollback on SLI regression.",
}
