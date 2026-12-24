"""Pre-sales answers and the integration guide, written from the current settings."""

from .claims_system import TARGET_FIELDS
from .documents import PLAN

# (requirement, met, answer)
REQUIREMENTS = [
    ("A person checks AI output before it reaches the claims system", True,
     "A request is sent only after a reviewer approves it on the Review screen."),
    ("Reviewers can override a wrong value", True,
     "An override needs a reason. It is logged and added to the test set."),
    ("A resent request does not create a second authorization", True,
     "Each document has a fixed idempotency key and the claims system answers 409 to a repeat."),
    ("Status updates from the claims system are authenticated", True,
     "Webhooks carry an HMAC SHA-256 signature. A wrong signature gets 401."),
    ("A reading change is tested before release", True,
     "The release is blocked if any field on the test set gets worse or accuracy is under 95%."),
    ("Handwritten forms and scanned images", False,
     "This build reads text only. Image reading would be separate work."),
    ("Submit through X12 278 or a FHIR prior authorization API", False,
     "This build posts JSON to a REST endpoint. Neither standard is implemented."),
    ("Single sign-on (SAML) for reviewers", False, "This demo has no sign-in."),
]


def guide(mapping: dict, version: str) -> str:
    lines = [f"# Integration guide: {PLAN}", "", f"Reading rules in use: {version}", "", "## Field mapping", "",
             "| Our field | Claims system field |", "|---|---|"]
    lines += [f"| {ours} | {theirs} |" for ours, theirs in TARGET_FIELDS.items()]
    lines += ["", "## Formats", ""] + [f"- {k}: {v}" for k, v in mapping.items()]
    lines += ["", "## Calls", "",
              "- `POST /customer/claims/v1/authorizations` with an `Idempotency-Key` header: 201, 409 or 422.",
              "- Status webhook to `POST /api/webhooks/claims-status`, header `X-Signature: sha256=<hmac>`.",
              "", "## Reviewer training checklist", "",
              "1. Read the source document next to the fields. Check each highlighted value.",
              "2. Override a wrong value and say why. Do not approve around a failed check.",
              "3. If a send fails, read the reason on the Integration screen before retrying.",
              "", "## Requirements", ""]
    lines += [f"- [{'x' if met else ' '}] {need}: {answer}" for need, met, answer in REQUIREMENTS]
    return "\n".join(lines) + "\n"
