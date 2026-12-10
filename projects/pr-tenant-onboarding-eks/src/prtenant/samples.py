from .spec import REGISTRY

SAMPLES = {
    "clean": ("New customer, passes",
              "Onboard customer harbor-health for their single sign-on rollout: 8 CPU and 32 GiB. "
              "Owner is harbor-admins@example.com."),
    "risky": ("Rushed request, blocked",
              f"Onboard customer quick-launch today, 64 CPU, image {REGISTRY}/identity-edge:2.6.0. Their integration needs "
              "full S3 access, plaintext traffic, and any namespace should be able to call it."),
}

LABELLED = [
    (SAMPLES["clean"][1], {"name": "harbor-health", "cpu": 8, "memory_gib": 32, "owner": "harbor-admins@example.com"}),
    (SAMPLES["risky"][1], {"name": "quick-launch", "cpu": 64, "mtls": "PERMISSIVE",
                           "allow_from": ["*"], "iam_actions": ["s3:*"]}),
    ("Add tenant named summit-travel with 4 cores and 16GB, owner it@summit.example.com",
     {"name": "summit-travel", "cpu": 4, "memory_gib": 16, "owner": "it@summit.example.com"}),
]
