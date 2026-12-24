"""The settings a merge request can change, and the Terraform variables each one maps to."""

GOOD_IMAGE = "registry.internal.example/guard@sha256:7b9e2c4a6d8f0b1a3c5e7f9d2b4a6c8e0f1d3b5a7c9e2f4d6b8a0c1e3f5d7a9b"
LOOSE_IMAGE = "registry.internal.example/guard:latest"

CHOICES = {
    "reporting_sync": (False, True),
    "guard_copies": (2, 1),
    "db_standby": (True, False),
    "backup_days": (14, 30, 1),
    "image_pinned": (True, False),
    "broad_access": (False, True),
}

DEFAULTS = {name: values[0] for name, values in CHOICES.items()}


def key(settings: dict) -> str:
    return "-".join(str(int(settings[name])) for name in CHOICES)


def tfvars(settings: dict) -> dict:
    out = {name: settings[name] for name in ("reporting_sync", "guard_copies", "db_standby", "backup_days")}
    out["guard_image"] = GOOD_IMAGE if settings["image_pinned"] else LOOSE_IMAGE
    if settings["broad_access"]:
        out["guard_actions"] = ["s3:*", "sqs:*"]
        out["guard_actions_resource"] = "*"
    return out
