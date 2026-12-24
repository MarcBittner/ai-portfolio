"""Six invented services, each with what its team asked for and the configuration they submitted."""

from .standards import standard_config


def _service(sid, team, namespace, tier, target, channel, data_classes, viewers, **mistakes):
    svc = {
        "id": sid,
        "team": team,
        "namespace": namespace,
        "cluster": "prod-east",
        "environment": "prod",
        "tier": tier,
        "availability_target": target,
        "on_call_channel": channel,
        "data_classes": data_classes,
        "viewer_group": viewers,
    }
    draft = standard_config(svc)
    for key, value in mistakes.items():
        if key == "delays":
            for severity, minutes in value.items():
                if minutes is None:
                    draft["alerting"]["delay_minutes"].pop(severity)
                else:
                    draft["alerting"]["delay_minutes"][severity] = minutes
        elif key == "environment_filter":
            draft["zone"]["environment"] = value
        elif key == "owner_tag":
            draft["tags"]["owner"] = value
        elif key == "notify_to":
            draft["alerting"]["channel"] = value
        elif key == "slo":
            draft["slo"]["target"] = value
        elif key == "masking":
            draft["masking"] = value
        elif key == "viewer_permission":
            draft["access"][0]["permission"] = value
    svc["draft"] = draft
    return svc


SERVICES = [
    _service("checkout-api", "payments", "checkout", 1, 99.95, "pagerduty:payments-primary",
             ["email", "card"], "grp-payments-viewers",
             environment_filter=None, delays={"SLOWDOWN": 30}, masking=["email"]),
    _service("claims-portal", "claims", "claims", 1, 99.9, "pagerduty:claims-primary",
             ["email", "ssn"], "grp-claims-viewers",
             delays={"RESOURCE": None}, masking=["email"], viewer_permission="write"),
    _service("member-login", "identity", "identity", 1, 99.95, "pagerduty:identity-primary",
             ["email"], "grp-identity-viewers"),
    _service("rating-batch", "pricing", "rating", 2, 99.5, "slack:#pricing-oncall",
             ["member_id"], "grp-pricing-viewers",
             owner_tag="", slo=99.0),
    _service("notify-worker", "messaging", "notifications", 3, 99.0, "slack:#messaging-alerts",
             ["email"], "grp-messaging-viewers",
             notify_to="email:team-inbox"),
    _service("reporting-ui", "analytics", "reporting", 3, 99.0, "slack:#analytics-help",
             [], "grp-analytics-viewers"),
]

BY_ID = {s["id"]: s for s in SERVICES}
