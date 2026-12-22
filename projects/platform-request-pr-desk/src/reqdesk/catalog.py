"""The service catalog: what a team may ask for, and the Terraform module each request becomes."""

CLOUDS = {"aws": "AWS", "azure": "Azure", "gcp": "GCP"}
ENVS = ["dev", "test", "prod"]
DATA_CLASSES = {"internal": "Internal", "sox": "Financial reporting (SOX)", "pci": "Card data (PCI)"}
ITEMS = {
    "storage": {"label": "Object storage", "clouds": ["aws", "azure", "gcp"]},
    "access": {"label": "Team access", "clouds": ["aws", "azure", "gcp"]},
    "service": {"label": "Container service with monitor", "clouds": ["aws"]},
}
LEVELS = {"read": "Read only", "write": "Read and write", "admin": "Full administrator"}
ROLES = {
    "aws": {
        "read": "arn:aws:iam::aws:policy/ReadOnlyAccess",
        "write": "arn:aws:iam::aws:policy/PowerUserAccess",
        "admin": "arn:aws:iam::aws:policy/AdministratorAccess",
    },
    "azure": {"read": "Reader", "write": "Contributor", "admin": "Owner"},
    "gcp": {"read": "roles/viewer", "write": "roles/editor", "admin": "roles/owner"},
}
TEAMS = {
    "claims": {"label": "Claims intake", "cost_center": "CC-410", "lead": "Priya Nair"},
    "policy": {"label": "Policy services", "cost_center": "CC-220", "lead": "Marcus Lee"},
    "billing": {"label": "Premium billing", "cost_center": "CC-330", "lead": "Dana Ortiz"},
    "broker": {"label": "Broker portal", "cost_center": "CC-150", "lead": "Sam Okafor"},
}
APPROVERS = ["Platform: Jordan Reyes", "Platform: Alex Kim", "Change board: Robin Shah"]
