"""Okta and Falcon events normalised to UDM, and three detections over them."""

from . import data


def _minutes(ts):
    hours, minutes = ts.split(":")
    return int(hours) * 60 + int(minutes)


def to_udm(event):
    kind = "USER_LOGIN" if event["source"] == "okta" else "STATUS_UPDATE"
    return {
        "metadata": {"event_timestamp": event["ts"], "event_type": kind,
                     "vendor_name": "Okta" if event["source"] == "okta" else "CrowdStrike",
                     "product_event_type": event["event"]},
        "principal": {"hostname": event["host"], "ip": event.get("ip", ""), "user": {"userid": event["user"]}},
        "target": {"application": event.get("app", "")},
        "security_result": {"action": "BLOCK" if event["event"] == "push_denied" else "ALLOW"},
    }


def _yaral(name, events, match, condition):
    return f'rule {name} {{\n  meta:\n    severity = "HIGH"\n  events:\n{events}\n  match:\n    {match}\n  condition:\n    {condition}\n}}'


RULES = [
    {
        "id": "push_fatigue", "name": "Sign-in succeeds after repeated denied pushes",
        "action": "Revoke sessions, reset the factor, require Okta FastPass",
        "first": "push_denied", "min_count": 5, "window": 10, "join": "user",
        "yaral": _yaral(
            "okta_push_fatigue_then_success",
            '    $deny.metadata.product_event_type = "push_denied"\n    $deny.principal.user.userid = $user\n'
            '    $ok.metadata.product_event_type = "signin_success"\n    $ok.principal.user.userid = $user\n'
            "    $deny.metadata.event_timestamp.seconds < $ok.metadata.event_timestamp.seconds",
            "$user over 10m", "#deny >= 5 and $ok"),
    },
    {
        "id": "detection_then_signin", "name": "Sign-in from a host with a fresh high detection",
        "action": "Contain the host, revoke sessions, triage the detection",
        "first": "detection_high", "min_count": 1, "window": 60, "join": "host",
        "yaral": _yaral(
            "signin_from_host_with_high_detection",
            '    $edr.metadata.product_event_type = "detection_high"\n    $edr.principal.hostname = $host\n'
            '    $ok.metadata.product_event_type = "signin_success"\n    $ok.principal.hostname = $host\n'
            "    $edr.metadata.event_timestamp.seconds < $ok.metadata.event_timestamp.seconds",
            "$host over 1h", "$edr and $ok"),
    },
    {
        "id": "sensor_degraded_signin", "name": "Sign-in from a host whose sensor is degraded",
        "action": "Repair the sensor; hold internal apps until it reports",
        "first": "sensor_reduced", "min_count": 1, "window": 60, "join": "host",
        "yaral": _yaral(
            "signin_from_host_with_degraded_sensor",
            '    $edr.metadata.product_event_type = "sensor_reduced"\n    $edr.principal.hostname = $host\n'
            '    $ok.metadata.product_event_type = "signin_success"\n    $ok.principal.hostname = $host\n'
            "    $edr.metadata.event_timestamp.seconds < $ok.metadata.event_timestamp.seconds",
            "$host over 1h", "$edr and $ok"),
    },
]


def evaluate(events=None):
    events = data.EVENTS if events is None else events
    hits = []
    for rule in RULES:
        for ok in (e for e in events if e["event"] == "signin_success"):
            end = _minutes(ok["ts"])
            prior = [e for e in events if e["event"] == rule["first"] and e[rule["join"]] == ok[rule["join"]]
                     and 0 < end - _minutes(e["ts"]) <= rule["window"]]
            if len(prior) < rule["min_count"]:
                continue
            trace = next((s["id"] for s in data.SIGNINS if s["user"] == ok["user"] and s["host"] == ok["host"]
                          and s["time"] == ok["ts"]), None)
            hits.append({"rule": rule["id"], "name": rule["name"], "action": rule["action"], "user": ok["user"],
                         "host": ok["host"], "trace": trace,
                         "events": [to_udm(e) for e in sorted(prior, key=lambda e: e["ts"])] + [to_udm(ok)]})
    return {"events_read": len(events), "hits": hits,
            "rules": [{k: r[k] for k in ("id", "name", "yaral")} for r in RULES]}
