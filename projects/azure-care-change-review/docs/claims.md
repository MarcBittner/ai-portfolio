# Claims

Run on a local copy, Python 3.11. pytest: 15 passed.

- "The review reads the Terraform, not the ticket." | src/carereview/review.py:23 | app: "Automatic" changed to "Manual" in data.tf gave a missed target; pytest, test_hand_edit_is_reviewed
- "A new kind of database that is open to the internet passes unseen." | src/carereview/checks.py:18 | POST /api/review with an added azurerm_postgresql_flexible_server with public access: "Ready for a second engineer to approve"
- "Safe and available are two separate gates." | src/carereview/review.py:29 | app: the one-region change shows PASS on every safeguard and is blocked
- "The one-region change passes all eight safeguards and is still blocked, because the outage drill fails." | tests/test_review.py:17 | pytest, test_each_proposed_change; seen in the app
- "Terraform that does not parse is not approved." | src/carereview/terraform.py:47 | POST /api/review: a broken file gave 422, for_each over var.r gave 422, public access set to var.x failed the first safeguard
- "Limit: modules are skipped without a warning." | src/carereview/terraform.py:68 | POST /api/review with an added module block: "Ready for a second engineer to approve"
- "The runbook follows the code." | src/carereview/review.py:52 | app: the one-region runbook reads "not deployed in the second region: build it with Terraform during the outage"
- "Limit: the first and last steps are fixed text." | src/carereview/review.py:53 | the one-region runbook still ends with a check from Central US
- "Under **If East US 2 is lost**, opening a care plan takes 120 minutes against a target of 90." | src/carereview/drill.py:31 | seen in the app
- "It is ready for a second engineer, and the total under **Monthly cost** goes from $3,642 to $4,138." | src/carereview/cost.py:12 | seen in the app: Total $3,642 and $4,138
- "Five sample changes and the main branch, each open to your own edits" | src/carereview/changes.py:14 | counted in the list
- "Eight checks, each with the HIPAA or SOC 2 rule it supports" | src/carereview/checks.py:94 | counted on the page
- "**Limits on edits:** a file may hold up to 12,000 characters, and only the six files of the platform are accepted." | src/carereview/api.py:13 | read in the code; six .tf files counted in src/carereview/infra; an unknown file name gave 422 in pytest

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy.
- The Terraform itself: it is only parsed. It was not planned or applied.

## Pictures

- Pending: `docs/main.webp` (one-region change) and `docs/after.webp` (vendor change, Safeguards).

## Unsure

- Nothing left.
