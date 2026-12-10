"""Detection rules the blue team already has, and ones the exercise proposes."""
from __future__ import annotations

DEPLOYED = {
    "cloud.secrets.read": "Secrets read by a role outside its usual set",
    "api.key.create": "New admin API key",
}
PROPOSED = {
    "ci.token.use": "CI job token used from outside the build network",
    "cloud.assume_role": "Deploy role assumed from an unprotected branch",
    "api.admin.new_source": "Admin API call from a never-seen address",
    "payouts.destination.change": "Payout bank account changed",
}
