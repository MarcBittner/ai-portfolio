from .terraform import BASELINE


def _swap(text: str, old: str, new: str) -> str:
    if old not in text:
        raise ValueError(f"scenario no longer matches the baseline: {old!r}")
    return text.replace(old, new, 1)


DEBUG_ACCESS = _swap(
    _swap(BASELINE, 'cidr_blocks = ["10.20.0.0/16"]', 'cidr_blocks = ["0.0.0.0/0"]'),
    "publicly_accessible     = false", "publicly_accessible     = true")

UPLOADS = BASELINE + """
resource "aws_s3_bucket" "uploads" {
  bucket = "claims-uploads"
}

resource "aws_iam_role_policy" "uploads" {
  name = "claims-uploads"
  role = "claims-api"
  policy = jsonencode({
    Statement = [{
      Effect   = "Allow"
      Action   = "s3:*"
      Resource = "*"
    }]
  })
}
"""

RENAME = _swap(BASELINE, 'identifier              = "claims-db"', 'identifier              = "claims-status-db"')

SCALE = _swap(BASELINE, "instance_types = [var.node_type]", 'instance_types = ["m6i.xlarge"]')

SCENARIOS = [
    {"id": "debug", "title": "Open the database so a developer can debug", "terraform": DEBUG_ACCESS},
    {"id": "uploads", "title": "AI-drafted: add a bucket for claim document uploads", "terraform": UPLOADS},
    {"id": "rename", "title": "Tidy up: rename the database", "terraform": RENAME},
    {"id": "scale", "title": "Larger API nodes before the filing deadline", "terraform": SCALE},
]
