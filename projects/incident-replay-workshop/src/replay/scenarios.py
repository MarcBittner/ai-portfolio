"""Three invented incidents. Error rates are fractions of requests that fail."""

SLO = 0.999
PAGE_MINUTE = 5

ACTIONS = {
    "declare": {"label": "Declare the incident", "group": "Tell people", "minutes": 2},
    "status": {"label": "Post a status update", "group": "Tell people", "minutes": 3},
    "deploys": {"label": "Check recent deploys", "group": "Look", "minutes": 4},
    "logs": {"label": "Read the error logs", "group": "Look", "minutes": 4},
    "database": {"label": "Check the database", "group": "Look", "minutes": 4},
    "rollback": {"label": "Roll back the last release", "group": "Change", "minutes": 6},
    "quarantine": {"label": "Set the bad message aside", "group": "Change", "minutes": 5},
    "stop_job": {"label": "Stop the batch job", "group": "Change", "minutes": 3},
    "restart": {"label": "Restart the servers", "group": "Change", "minutes": 4},
    "scale": {"label": "Add more servers", "group": "Change", "minutes": 5},
    "failover": {"label": "Fail over the database", "group": "Change", "minutes": 8},
}

SCENARIOS = {
    "checkout": {
        "title": "Checkout is failing after a release",
        "service": "checkout-api",
        "severity": "SEV2",
        "requests_per_minute": 12000,
        "bad_rate": 0.06,
        "fix": "rollback",
        "cause": "A release shipped during the holiday code freeze and reads a price field that older carts do not have.",
        "clues": {
            "deploys": "checkout-api release 418 went out 3 minutes before the errors started, as a freeze exception.",
            "logs": "KeyError: 'unit_price' on carts created before today.",
            "database": "Latency, connections and replication are all normal.",
        },
        "effects": {},
        "guard": "A release went out in the 30 minutes before the errors started",
    },
    "notifications": {
        "title": "Order emails are stuck in the queue",
        "service": "notification-worker",
        "severity": "SEV3",
        "requests_per_minute": 4000,
        "bad_rate": 0.03,
        "fix": "quarantine",
        "cause": "One malformed message from a partner crashes each worker that picks it up, then goes back on the queue.",
        "clues": {
            "deploys": "No release to this service in 9 days.",
            "logs": "Workers crash on message 88213 again and again: invalid byte in the recipient name.",
            "database": "Latency, connections and replication are all normal.",
        },
        "effects": {},
        "guard": "Workers keep crashing on the same message",
    },
    "search": {
        "title": "Search is timing out",
        "service": "search-api",
        "severity": "SEV2",
        "requests_per_minute": 9000,
        "bad_rate": 0.12,
        "fix": "stop_job",
        "cause": "A month-end report job holds most of the database connections, so search requests wait and time out.",
        "clues": {
            "deploys": "No release to this service today.",
            "logs": "Timeout waiting for a database connection after 5000 ms.",
            "database": "Connections are at 500 of 500. The month-end report job holds 410 of them.",
        },
        "effects": {
            "restart": {"factor": 0.5, "lasts": 5, "note": "Errors halve while connections reset, then return."},
            "scale": {"factor": 1.5, "lasts": None, "note": "New servers ask for more connections. Errors rise."},
        },
        "guard": "A batch job holds most of the database connections",
    },
}

DEFAULT_EFFECTS = {
    "failover": {"factor": 3.0, "lasts": 6, "note": "The failover drops connections for several minutes."},
}
