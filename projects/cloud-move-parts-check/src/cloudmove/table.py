"""The written table: the parts, their choices, and what the plans cannot say by themselves.

Each row here has a test in tests/test_verdicts.py.
"""

# part, name, what it is in plain words
PARTS = [
    ("app", "Program", "the service itself, shipped as a container (a sealed package)"),
    ("rollout", "Rollout", "Flux, a tool, keeps the machines matching git (a history of files)"),
    ("cluster", "Cluster", "the machines that run containers (Kubernetes)"),
    ("network", "Network", "the private network around it"),
    ("database", "Database", "where records are kept (PostgreSQL)"),
    ("files", "File store", "where uploaded files are kept"),
    ("queue", "Queue", "the waiting line of jobs"),
    ("secret", "Secret store", "where passwords and keys are kept"),
    ("access", "Access rights", "what the program is allowed to do"),
    ("signin", "Sign-in", "how users log in"),
]

CHOICES = {
    "database": ("database", [
        ("managed", "Managed PostgreSQL (RDS or Cloud SQL)"),
        ("cnpg", "CloudNativePG, open source, in your cluster"),
    ]),
    "queue": ("queue", [
        ("managed", "Managed queue (Amazon SQS or Google Pub/Sub)"),
        ("nats", "NATS JetStream, open source, in your cluster"),
        ("eventbridge", "Amazon EventBridge (AWS only)"),
    ]),
    "signin": ("signin", [
        ("keycloak", "Keycloak, open source, in your cluster"),
        ("cognito", "Amazon Cognito (AWS only)"),
    ]),
    "access": ("grant", [
        ("exact", "Only the rights the program uses"),
        ("wildcard", "Quick fix: a much broader grant"),
    ]),
}

DEFAULTS = {"queue": "managed", "database": "managed", "signin": "keycloak", "grant": "exact"}

# Which part a Kubernetes object belongs to, by kind and name.
OBJECTS = {
    ("Deployment", "app"): "app",
    ("Service", "app"): "app",
    ("Role", "app"): "app",
    ("RoleBinding", "app"): "app",
    ("ServiceAccount", "app"): "access",
    ("ConfigMap", "app-config"): "files",
    ("StatefulSet", "queue"): "queue",
    ("Service", "queue"): "queue",
    ("Cluster", "database"): "database",
    ("Deployment", "signin"): "signin",
    ("Service", "signin"): "signin",
    ("GitRepository", "intake"): "rollout",
    ("Kustomization", "intake"): "rollout",
}

# Refused: a choice with nothing to move to. The second plan stops on it as well.
CLOUD_ONLY = {
    ("queue", "eventbridge"): {
        "reason": "EventBridge is an event service that only AWS runs. The rules you write for it are in its own "
                  "format, and the Google code has nothing to plan in its place.",
        "replacement": "nats",
        "source": "https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-event-patterns.html",
    },
    ("signin", "cognito"): {
        "reason": "Your users' accounts would live inside Cognito, which only AWS runs. AWS's guidance for "
                  "exporting them says passwords are not exported.",
        "replacement": "keycloak",
        "source": "https://docs.aws.amazon.com/solutions/latest/cognito-user-profiles-export-reference-architecture/overview.html",
    },
}

WILDCARD = {
    "reason": "The plan gives the program every file right on every bucket, or a project-wide editor role. "
              "A wildcard is refused.",
    "replacement": "exact",
    "source": "",
}


def _planned(resources, kind, test):
    return any(r["type"] == kind and test(r["values"]) for r in resources)


# Parts that look the same on both sides and do not behave the same.
DIFFERENCES = [
    {
        "part": "files",
        "aws": lambda r: _planned(r, "aws_s3_bucket_object_lock_configuration", lambda v: True),
        "gcp": lambda r: _planned(r, "google_storage_bucket", lambda v: v.get("retention_policy")),
        "text": "Both keep files for 30 days. A plain delete on S3 succeeds and only hides the file behind a marker. "
                "Google refuses the delete.",
        "sources": [
            "https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html",
            "https://docs.cloud.google.com/storage/docs/bucket-lock",
        ],
    },
    {
        "part": "queue",
        "aws": lambda r: _planned(r, "aws_sqs_queue", lambda v: v.get("fifo_queue")),
        "gcp": lambda r: _planned(r, "google_pubsub_subscription", lambda v: v.get("enable_message_ordering")),
        "text": "Both keep jobs in order, by different rules. Amazon SQS drops a repeat sent within 5 minutes. "
                "Google Pub/Sub may deliver a job again, and keeps order per key within one region.",
        "sources": [
            "https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-exactly-once-processing.html",
            "https://docs.cloud.google.com/pubsub/docs/ordering",
        ],
    },
]
