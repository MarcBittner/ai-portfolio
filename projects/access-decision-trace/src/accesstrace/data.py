"""Invented fleet, sign-ins and execution telemetry."""

APPS = {
    "mail": {"name": "Email and calendar", "tier": "standard"},
    "tickets": {"name": "Field service tickets", "tier": "internal"},
    "billing": {"name": "Subscriber billing", "tier": "internal"},
    "netadmin": {"name": "Network operations console", "tier": "privileged"},
}

MIN_OS = {"macOS": "14.6", "Windows": "10.0.22631"}


def _device(host, os, version, **over):
    device = {
        "host": host, "os": os, "version": version, "registered": True, "managed": True, "encrypted": True,
        "sensor": "running", "policy": "prevent", "contained": False, "open_detection": None,
    }
    device.update(over)
    return device


DEVICES = {
    d["host"]: d
    for d in [
        _device("MAC-NOC-014", "macOS", "15.1"),
        _device("WIN-FLD-203", "Windows", "10.0.22631", sensor="reduced"),
        _device("WIN-CSR-118", "Windows", "10.0.19045"),
        _device("MAC-ENG-032", "macOS", "15.0", open_detection="Credential dumping from a browser store (High)"),
        _device("BYOD-7F2A", "Windows", "10.0.22631", registered=False, managed=False, encrypted=False, sensor="missing", policy="none"),
        _device("WIN-FLD-219", "Windows", "10.0.22631"),
    ]
}

SIGNINS = [
    {"id": "s1", "user": "priya.raman", "role": "Network operations engineer", "groups": ["netops"], "app": "netadmin", "factor": "fastpass", "host": "MAC-NOC-014", "time": "08:02"},
    {"id": "s2", "user": "luis.ortega", "role": "Field technician", "groups": ["field"], "app": "tickets", "factor": "push", "host": "WIN-FLD-203", "time": "08:17"},
    {"id": "s3", "user": "dana.cole", "role": "Customer support agent", "groups": ["support"], "app": "billing", "factor": "push", "host": "WIN-CSR-118", "time": "08:40"},
    {"id": "s4", "user": "sam.webb", "role": "Software engineer", "groups": ["netops"], "app": "netadmin", "factor": "fastpass", "host": "MAC-ENG-032", "time": "09:12"},
    {"id": "s5", "user": "luis.ortega", "role": "Field technician", "groups": ["field"], "app": "mail", "factor": "push", "host": "BYOD-7F2A", "time": "09:31"},
    {"id": "s6", "user": "noor.haddad", "role": "Field technician", "groups": ["field"], "app": "netadmin", "factor": "sms", "host": "WIN-FLD-219", "time": "10:05"},
]

APP_GROUPS = {"billing": ["support"], "netadmin": ["netops"], "tickets": ["field", "netops", "support"], "mail": ["field", "netops", "support"]}

# (host, ring, process, publisher or None, path, runs in 30 days, what the business says it is)
EXECUTIONS = [
    ("WIN-FLD-203", "field", "splice-report.exe", "Lumen Test Instruments", r"C:\Program Files\SpliceReport", 212, "Fiber splice and OTDR reporting tool used by field crews"),
    ("WIN-FLD-219", "field", "splice-report.exe", "Lumen Test Instruments", r"C:\Program Files\SpliceReport", 188, "Fiber splice and OTDR reporting tool used by field crews"),
    ("WIN-FLD-219", "field", "ont-provision.ps1", None, r"C:\Tools\provision", 64, "In-house script that provisions customer terminals"),
    ("WIN-CSR-118", "support", "remote-desk-free.exe", "QuickReach Ltd", r"C:\Users\dana\Downloads", 9, "Unapproved remote access tool"),
    ("WIN-CSR-118", "support", "invoice_viewer.exe", None, r"C:\Users\dana\AppData\Local\Temp", 1, "Unsigned program started from an email attachment"),
    ("MAC-NOC-014", "it", "packet-capture", "OpenCapture Foundation", "/Applications/PacketCapture.app", 41, "Packet analyzer used by network operations"),
    ("MAC-ENG-032", "it", "cred-helper", None, "/private/tmp", 3, "Unsigned binary tied to the open detection"),
]

RINGS = ["it", "field", "support"]
UNWANTED = {"remote-desk-free.exe", "invoice_viewer.exe", "cred-helper"}


def _ev(ts, source, event, user, host, **extra):
    return {"ts": ts, "source": source, "event": event, "user": user, "host": host, **extra}


EVENTS = (
    [_ev(f"09:0{i}", "okta", "push_denied", "dana.cole", "unknown", ip="203.0.113.77") for i in range(1, 7)]
    + [
        _ev("09:08", "okta", "signin_success", "dana.cole", "unknown", ip="203.0.113.77", app="Okta dashboard"),
        _ev("08:58", "falcon", "detection_high", "sam.webb", "MAC-ENG-032"),
        _ev("09:12", "okta", "signin_success", "sam.webb", "MAC-ENG-032", ip="198.51.100.20", app="netadmin"),
        _ev("08:11", "falcon", "sensor_reduced", "luis.ortega", "WIN-FLD-203"),
        _ev("08:17", "okta", "signin_success", "luis.ortega", "WIN-FLD-203", ip="198.51.100.41", app="tickets"),
        _ev("08:02", "okta", "signin_success", "priya.raman", "MAC-NOC-014", ip="198.51.100.9", app="netadmin"),
        _ev("10:20", "okta", "push_denied", "priya.raman", "MAC-NOC-014", ip="198.51.100.9"),
        _ev("10:21", "okta", "signin_success", "priya.raman", "MAC-NOC-014", ip="198.51.100.9", app="mail"),
    ]
)
