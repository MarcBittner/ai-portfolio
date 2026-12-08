"""Synthetic pages for a fictional fleet-telemetry product. Experiments only read these fixtures."""
from dataclasses import dataclass

CAUSES = {
    "bad_deploy": "a bad deployment of the paging service",
    "dependency": "a failing downstream dependency",
    "capacity": "saturation from a traffic surge",
    "config": "a runtime configuration or flag change",
}

# Each experiment: what it costs and which causes it can speak to.
EXPERIMENTS = {
    "deploy_history": ("List deploys in the last hour", 2, ("bad_deploy",)),
    "version_split": ("Compare error rate by running version", 6, ("bad_deploy",)),
    "dependency_health": ("Probe downstream dependencies", 4, ("dependency",)),
    "saturation": ("Read CPU, queue depth and request rate", 3, ("capacity",)),
    "flag_audit": ("Diff config and feature flags", 3, ("config",)),
    "log_signature": ("Cluster the new error log lines", 9, ("bad_deploy", "dependency", "config")),
}


@dataclass(frozen=True)
class Incident:
    id: str
    team: str
    service: str
    alert: str
    severity: str
    customer_error_pct: float
    truth: str | None
    # experiment -> (finding, {cause: weight}); weight > 0 supports, < 0 refutes
    results: dict
    deploy: str | None = None


def _quiet(**over):
    base = {
        "deploy_history": ("No deploy of this service in the last hour.", {"bad_deploy": -3}),
        "version_split": ("Only one version is running; no split to compare.", {"bad_deploy": -1}),
        "dependency_health": ("All downstream dependencies answer within SLO.", {"dependency": -3}),
        "saturation": ("CPU, queue depth and request rate are at the weekly baseline.", {"capacity": -3}),
        "flag_audit": ("No config or flag change in the window.", {"config": -3}),
        "log_signature": ("No new log signature; the usual noise only.", {}),
    }
    base.update(over)
    return base


INCIDENTS = [
    Incident(
        "page-101", "telematics", "trip-ingest",
        "trip-ingest 5xx ratio 7.4% (SLO 0.5%) for 6 minutes", "SEV3", 7.4, "bad_deploy",
        _quiet(
            deploy_history=("Deploy v412 of trip-ingest finished 8 minutes before the alert.", {"bad_deploy": 2}),
            version_split=("v412 pods fail 14% of requests; v411 pods fail 0.2%.", {"bad_deploy": 4}),
            log_signature=("New signature: KeyError 'odometer_m' in the v412 decoder.", {"bad_deploy": 2}),
        ),
        "v412",
    ),
    Incident(
        "page-102", "safety-video", "clip-upload",
        "clip-upload p99 latency 41 s (SLO 8 s)", "SEV3", 3.1, "dependency",
        _quiet(
            deploy_history=("Deploy v88 of clip-upload finished 50 minutes before the alert.", {"bad_deploy": 1}),
            version_split=("Old and new pods are equally slow.", {"bad_deploy": -4}),
            dependency_health=("Object store PUT p99 is 38 s, normally 0.4 s.", {"dependency": 5}),
            log_signature=("New signature: upstream timeout writing to the object store.", {"dependency": 2}),
        ),
        "v88",
    ),
    Incident(
        "page-103", "driver-apps", "hos-sync",
        "hos-sync queue age 11 minutes and rising", "SEV3", 1.2, "capacity",
        _quiet(
            saturation=("Request rate is 3.4x baseline after a fleet reconnect; workers at 98% CPU.", {"capacity": 5}),
        ),
    ),
    Incident(
        "page-104", "telematics", "geofence-eval",
        "geofence-eval error ratio 12% for 4 minutes", "SEV3", 12.0, "config",
        _quiet(
            flag_audit=("Flag polygon_v2 went from 5% to 100% two minutes before the alert.", {"config": 5}),
            log_signature=("New signature: invalid polygon ring from the polygon_v2 path.", {"config": 2}),
        ),
    ),
    Incident(
        "page-105", "equipment", "sensor-rollup",
        "sensor-rollup error ratio 2.2% for 3 minutes", "SEV3", 2.2, None,
        _quiet(
            deploy_history=("Deploy v19 finished 55 minutes before the alert.", {"bad_deploy": 1}),
            version_split=("Errors are spread evenly across hosts and versions.", {"bad_deploy": -3}),
        ),
        "v19",
    ),
    Incident(
        "page-106", "safety-video", "event-scorer",
        "event-scorer 5xx ratio 18% for 5 minutes", "SEV3", 18.0, "bad_deploy",
        _quiet(
            deploy_history=("Deploy v57 of event-scorer finished 6 minutes before the alert.", {"bad_deploy": 2}),
            version_split=("v57 pods fail 31% of requests; v56 pods fail 0.1%.", {"bad_deploy": 4}),
        ),
        "v57",
    ),
]

BY_ID = {i.id: i for i in INCIDENTS}

# Replayed history per team: (pages replayed, agent root causes confirmed by the responder, wrong rollbacks).
TEAM_HISTORY = {
    "telematics": (64, 60, 0),
    "safety-video": (41, 36, 0),
    "driver-apps": (18, 14, 0),
    "equipment": (7, 6, 0),
}
