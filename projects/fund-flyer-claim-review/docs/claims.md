# Claims

- "The model proposes, code judges and a person accepts." | src/flyerdesk/llm.py:24 | stub reply with "9%": rejected; reused digits passed; "Your returns are assured." returned no flag
- "Some flags cannot be waived." | src/flyerdesk/reviews.py:109 | waive on claim 2 with a 30 character reason: refused; "Past performance aside, your returns are guaranteed." returned no flag
- "The finished flyer is checked again at sign-off." | src/flyerdesk/reviews.py:135 | test_removing_one_claim_can_break_another_and_sign_off_catches_it passed
- "The audit trail is hash-chained." | src/flyerdesk/reviews.py:22 | test_audit_chain_detects_an_edit passed; a chain with its last three entries removed still verified
- "22 labelled sentences scored for each rule" | src/flyerdesk/evaluate.py:16 | python -m flyerdesk.evaluate and the page button: 22 sentences, gate pass

## Not run

- Live address: none. scripts/not-live-demos.txt lists this project as taken down on 2026-12-20. Steps 1 to 5 were run in a local browser with no model configured.
- A real model: none was available. Model replies were stubbed.

## Pictures

Pending.

## Unsure
