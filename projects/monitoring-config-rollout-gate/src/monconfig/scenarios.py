"""Test scenarios run against a configuration: replayed problems and sample log lines."""

import re

from .standards import MAX_DELAY

PROBLEMS = [
    {"severity": "AVAILABILITY", "title": "Pods crash looping", "minutes": 12, "environment": "prod"},
    {"severity": "ERROR", "title": "Failure rate jumps to 8%", "minutes": 20, "environment": "prod"},
    {"severity": "SLOWDOWN", "title": "Response time degrades", "minutes": 25, "environment": "prod"},
    {"severity": "RESOURCE", "title": "Node memory saturation", "minutes": 45, "environment": "prod"},
    {"severity": "ERROR", "title": "Staging load test errors", "minutes": 40, "environment": "staging"},
]

MASKS = {
    "email": (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "<email>"),
    "card": (r"\b(?:\d[ -]?){12,15}\d\b", "<card>"),
    "ssn": (r"\b\d{3}-\d{2}-\d{4}\b", "<ssn>"),
    "member_id": (r"\bMBR-\d{6}\b", "<member-id>"),
}
SAMPLES = {
    "email": "password reset sent to jordan.ames@example.com",
    "card": "payment declined for card 4111 1111 1111 1111",
    "ssn": "claimant lookup failed ssn=078-05-1120",
    "member_id": "premium rated for MBR-204518",
}


def replay(svc, cfg):
    delays = cfg["alerting"]["delay_minutes"]
    out = []
    for problem in PROBLEMS:
        severity = problem["severity"]
        own = problem["environment"] == svc["environment"]
        scoped_out = not own and cfg["zone"]["environment"] == svc["environment"]
        if scoped_out:
            paged, outcome = False, "Filtered out by the management zone"
        elif severity not in delays:
            paged, outcome = False, "No rule for this severity"
        elif delays[severity] > problem["minutes"]:
            paged, outcome = False, f"Closed before the {delays[severity]} min delay ran out"
        else:
            paged, outcome = True, f"{cfg['alerting']['channel']} at minute {delays[severity]}"
        # A problem that closes inside the tier's allowed delay is not meant to page.
        expected = own and problem["minutes"] >= MAX_DELAY[svc["tier"]][severity]
        right_channel = not paged or cfg["alerting"]["channel"] == svc["on_call_channel"]
        out.append({**problem, "paged": paged, "outcome": outcome, "expected_page": expected,
                    "passed": paged == expected and right_channel})
    return out


def mask(line, classes):
    for name, (pattern, label) in MASKS.items():
        if name in classes:
            line = re.sub(pattern, label, line)
    return line


def leaked(line, classes):
    return [c for c in classes if re.search(MASKS[c][0], line)]


def log_tests(svc, cfg):
    out = []
    for data_class in svc["data_classes"]:
        stored = mask(SAMPLES[data_class], cfg["masking"])
        out.append({"data_class": data_class, "sent": SAMPLES[data_class], "stored": stored,
                    "passed": not leaked(stored, svc["data_classes"])})
    return out
