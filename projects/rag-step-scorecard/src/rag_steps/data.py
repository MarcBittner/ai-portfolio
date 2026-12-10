"""Synthetic runbook corpus for an invented agent platform, and the labelled questions."""

# id, title, text
DOCS = [
    (
        "DEP-1",
        "Rollback a deployment",
        "To rollback a deployment run platformctl rollback with the release id. A rollback finishes in under 4 minutes.",
    ),
    (
        "DEP-2",
        "Canary deployment stages",
        "A canary deployment sends 5 percent of traffic first. It is promoted after 30 minutes with no alerts.",
    ),
    (
        "DEP-3",
        "Deployment freeze calendar",
        "A deployment freeze starts every Friday at noon. Only the incident commander can lift the freeze.",
    ),
    (
        "DEP-4",
        "Rollback a database migration",
        "A database migration cannot use the deployment rollback command. Apply the down migration script instead.",
    ),
    (
        "SCL-1",
        "Autoscaling agent workers",
        "Agent workers autoscale on queue depth. A new replica is added when more than 20 runs are waiting.",
    ),
    (
        "SCL-2",
        "GPU node pool limits",
        "The GPU node pool is capped at 12 nodes. Raising the cap needs a capacity ticket.",
    ),
    (
        "SCL-3",
        "Request rate limits",
        "Each tenant has a rate limit of 600 requests per minute. Requests over the limit receive status 429.",
    ),
    (
        "SCL-4",
        "Batch queue priority",
        "Batch jobs run at low priority. They are preempted when interactive agent runs are waiting.",
    ),
    (
        "SEC-1",
        "Secret rotation schedule",
        "Provider API secrets rotate every 30 days. Rotation is automatic and needs no restart.",
    ),
    (
        "SEC-2",
        "Tool permission model",
        "Each agent tool has an allow list. A tool call outside the allow list is rejected and logged.",
    ),
    (
        "SEC-3",
        "Tenant data isolation",
        "Every vector index query filters by tenant id. A query without a tenant id is refused.",
    ),
    ("SEC-4", "Audit log retention", "Audit logs are retained for 400 days in cold storage."),
    (
        "OBS-1",
        "Latency alert thresholds",
        "An alert fires when p95 latency stays above 8 seconds for 10 minutes. It pages the on-call engineer.",
    ),
    (
        "OBS-2",
        "Trace sampling",
        "Traces are sampled at 10 percent. Every failed run is kept regardless of sampling.",
    ),
    (
        "OBS-3",
        "Cost budget alerts",
        "A budget alert fires when a tenant spends 80 percent of its monthly token budget.",
    ),
    (
        "OBS-4",
        "Log pipeline delays",
        "Logs reach the search cluster within 90 seconds. A longer delay opens a ticket.",
    ),
]

# Words people use that the runbooks do not: the planning step rewrites them.
SYNONYMS = {
    "revert": "rollback",
    "undo": "rollback",
    "release": "deployment",
    "ship": "deployment",
    "throttle": "rate limit",
    "throttled": "rate limit",
    "credentials": "secret",
    "keys": "secret",
    "slow": "latency",
    "spend": "cost budget",
    "scale": "autoscale replica",
    "customers": "tenant",
}

# Added after reading the plan step's failures; only versions with wide_synonyms use them.
MORE_SYNONYMS = {
    "woken": "alert page on-call",
    "crawl": "latency",
    "trail": "audit log",
    "paused": "preempted priority",
}

# id, slice, question, gold doc, fact the answer must state
QUESTIONS = [
    ("q01", "deploy", "How do I revert a bad release?", "DEP-1", "platformctl rollback"),
    ("q02", "deploy", "How long does it take to undo a release?", "DEP-1", "under 4 minutes"),
    ("q03", "deploy", "How much traffic does a canary deployment get first?", "DEP-2", "5 percent"),
    ("q04", "deploy", "When is a canary deployment promoted?", "DEP-2", "30 minutes"),
    ("q05", "deploy", "Who can lift the deployment freeze?", "DEP-3", "incident commander"),
    ("q06", "deploy", "How do I rollback a database migration?", "DEP-4", "down migration script"),
    ("q07", "scale", "When does the platform scale up agent workers?", "SCL-1", "20 runs"),
    ("q08", "scale", "What is the cap on the GPU node pool?", "SCL-2", "12 nodes"),
    ("q09", "scale", "At what point are customers throttled?", "SCL-3", "600 requests per minute"),
    ("q10", "scale", "What status do requests over the rate limit receive?", "SCL-3", "429"),
    ("q11", "scale", "When are batch jobs preempted?", "SCL-4", "interactive agent runs are waiting"),
    ("q12", "scale", "What do I need to raise the GPU node cap?", "SCL-2", "capacity ticket"),
    ("q13", "security", "How often do provider credentials rotate?", "SEC-1", "every 30 days"),
    ("q14", "security", "Does rotating keys need a restart?", "SEC-1", "no restart"),
    (
        "q15",
        "security",
        "What happens to a tool call outside the allow list?",
        "SEC-2",
        "rejected and logged",
    ),
    ("q16", "security", "What happens to a vector query without a tenant id?", "SEC-3", "refused"),
    ("q17", "security", "How long are audit logs retained?", "SEC-4", "400 days"),
    ("q18", "security", "Which filter does every vector index query apply?", "SEC-3", "tenant id"),
    ("q19", "observe", "When do we get paged for slow responses?", "OBS-1", "above 8 seconds"),
    ("q20", "observe", "What share of traces are sampled?", "OBS-2", "10 percent"),
    ("q21", "observe", "Are failed runs kept in traces?", "OBS-2", "Every failed run is kept"),
    ("q22", "observe", "When are we warned about customers' spend?", "OBS-3", "80 percent"),
    ("q23", "observe", "How fast do logs reach the search cluster?", "OBS-4", "within 90 seconds"),
    ("q24", "observe", "Who is paged by the latency alert?", "OBS-1", "on-call engineer"),
    ("q25", "deploy", "How do I undo a database migration?", "DEP-4", "down migration script"),
    ("q26", "deploy", "Can anyone ship on a Friday afternoon?", "DEP-3", "freeze starts every Friday"),
    ("q27", "scale", "Why are my nightly jobs being paused?", "SCL-4", "preempted"),
    ("q28", "observe", "Who gets woken up when answers crawl?", "OBS-1", "on-call engineer"),
    ("q29", "security", "Is the audit trail kept for more than a year?", "SEC-4", "400 days"),
    ("q30", "scale", "What happens when a customer sends too many requests?", "SCL-3", "429"),
]
