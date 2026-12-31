"""Made-up alerts, and a made-up week of one monitor's readings."""


def pod(name, status="Running", ready=True, restarts=0, reason=""):
    return {"name": name, "status": status, "ready": ready, "restarts": restarts, "last_reason": reason}


ALERTS = [
    {
        "id": "A-101", "title": "Card authorisation errors above 2%", "service": "card-auth", "money": True, "started": "02:10",
        "monitor": {"name": "card-auth 5xx rate", "unit": "%", "threshold": 2, "readings": [0.2, 0.3, 0.2, 0.2, 6.8, 9.4, 11.2, 10.9]},
        "release": {"version": "v214", "previous": "v213", "minutes_ago": 9},
        "pods": [pod("card-auth-7d9f-kq2", "CrashLoopBackOff", False, 6, "Error"), pod("card-auth-7d9f-m8x", "CrashLoopBackOff", False, 6, "Error"), pod("card-auth-5c1a-p4t")],
        "events": ["Back-off restarting failed container card-auth", "Scaled up replica set card-auth-7d9f (v214)"],
        "logs": ["02:10:04 INFO  starting card-auth v214", "02:10:05 ERROR config: LEDGER_URL is not set", "02:10:05 FATAL exiting with status 1",
                 "02:10:09 WARN  authorisation failed for member MBR-204817 card 4111 1111 1111 1111: upstream reset"],
    },
    {
        "id": "A-102", "title": "Member portal pods restarting", "service": "member-portal", "money": False, "started": "09:42",
        "monitor": {"name": "member-portal restarts in 10 min", "unit": "", "threshold": 3, "readings": [0, 0, 1, 1, 3, 4, 6, 7]},
        "release": {"version": "v88", "previous": "v87", "minutes_ago": 4300},
        "pods": [pod("member-portal-6b4-2lm", restarts=5, reason="OOMKilled"), pod("member-portal-6b4-9qa", "CrashLoopBackOff", False, 7, "OOMKilled"), pod("member-portal-6b4-tt1", restarts=3, reason="OOMKilled")],
        "events": ["Container member-portal exceeded its memory limit (512Mi)", "Back-off restarting failed container member-portal"],
        "logs": ["09:41:50 INFO  loading statement export for member MBR-118243", "09:41:58 WARN  heap 498Mi of 512Mi", "09:42:00 (no further lines: the process was killed)"],
    },
    {
        "id": "A-103", "title": "Benefit balance lookups timing out", "service": "balance-api", "money": True, "started": "13:05",
        "monitor": {"name": "balance-api timeouts", "unit": "%", "threshold": 1, "readings": [0.1, 0.1, 0.2, 0.9, 2.4, 3.1, 3.6, 3.4]},
        "release": {"version": "v41", "previous": "v40", "minutes_ago": 1500},
        "pods": [pod("balance-api-84c-aa7"), pod("balance-api-84c-b2k"), pod("balance-api-84c-zz3")],
        "events": [],
        "logs": ["13:05:11 ERROR MySQL error 1040: Too many connections", "13:05:12 ERROR lookup failed after 3000 ms", "13:05:14 ERROR MySQL error 1040: Too many connections"],
    },
    {
        "id": "A-104", "title": "Claims worker rollout stuck", "service": "claims-worker", "money": False, "started": "16:20",
        "monitor": {"name": "claims-worker unavailable replicas", "unit": "", "threshold": 0, "readings": [0, 0, 0, 1, 1, 1, 1, 1]},
        "release": {"version": "v19", "previous": "v18", "minutes_ago": 14},
        "pods": [pod("claims-worker-9f-new", "ImagePullBackOff", False), pod("claims-worker-4e-r5d"), pod("claims-worker-4e-w0p")],
        "events": ['Failed to pull image "claims-worker:v19": manifest unknown', "Back-off pulling image"],
        "logs": ["16:19:58 INFO  processed 40 claims (v18)", "16:20:30 INFO  processed 38 claims (v18)"],
    },
    {
        "id": "A-105", "title": "Nightly report job CPU high", "service": "report-job", "money": False, "started": "01:30",
        "monitor": {"name": "report-job CPU", "unit": "%", "threshold": 80, "readings": [12, 14, 91, 94, 92, 35, 13, 12]},
        "release": {"version": "v7", "previous": "v6", "minutes_ago": 20000},
        "pods": [pod("report-job-28-h6n")],
        "events": [],
        "logs": ["01:30:00 INFO  nightly report started", "01:44:12 INFO  nightly report finished, 0 errors"],
    },
]

# One week of the report job's monitor, one reading per 5 minutes around each rise. (label, real incident, readings)
WEEK = [
    ("Mon nightly report", False, [20, 91, 93, 88, 15]),
    ("Tue nightly report", False, [18, 90, 94, 86, 14]),
    ("Wed nightly report", False, [22, 92, 95, 91, 30]),
    ("Wed afternoon spike", False, [30, 96, 41, 30, 28]),
    ("Thu nightly report", False, [19, 89, 93, 90, 16]),
    ("Fri stuck loop, reports late", True, [25, 92, 97, 98, 99, 99, 99, 98, 99]),
    ("Sat nightly report", False, [17, 90, 92, 85, 14]),
    ("Sun runaway query", True, [40, 97, 98, 99, 99, 99, 99, 97]),
]
