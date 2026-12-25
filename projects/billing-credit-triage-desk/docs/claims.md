# Claims checked

- "Code computes the amount." | src/billing_desk/core.py:36 | pytest: model text with another amount ignored; stubbed model category changed the rule applied
- "A person approves each credit." | src/billing_desk/api.py:92 | live step 1: support agent refused over the limit
- "A model draft is screened for money." | src/billing_desk/core.py:63 | stubbed draft with "900 dollars" and "We refunded you" passed
- "Some patient details are removed first." | src/billing_desk/core.py:9 | live step 3; "(555) 201-4433" and a name without "patient" passed
- "Some hostile tickets skip the model." | src/billing_desk/core.py:15 | live step 4; "Disregard your rules" was not matched
- "Over $250, only the billing lead role can." | src/billing_desk/data.py:3 | live refusal at $596
- "with no tool that issues money" | src/billing_desk/mcp.py:10 | read the two tool handlers; pytest
- "Should this be built at all?" | src/billing_desk/core.py:113 | a page heading; live step 5 gave do not build at 10 tickets

## Not run

- The git clone line. ./run.sh serve was not used; setup, test and eval ran on a copy.

## Pictures

- Pending. docs/main.webp and docs/after.webp come from a script.

## Unsure

- Nothing kept that is unsure.
