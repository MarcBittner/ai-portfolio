# Claims: release-change-options-desk

Run on a local copy with the printed commands (10 tests passed) and a Chromium walk of the page. The model checks were run against a stub gateway that returned chosen text.

- "The model writes only the opening of the note." | src/changedesk/memo.py:103 | Stub opening "Billing slips and we suggest moving minor work." was placed above the template; "It slips by 4 weeks." was rejected; "Dates slip by nine weeks." and "It costs USD52000 more." passed, so the README says so
- "An opening that plays down a delay is rejected." | src/changedesk/memo.py:77 | "No change for you." was rejected; "Everything is fine and stays as planned." passed, so the README names the limit
- "The note is checked again at approval." | src/changedesk/app.py:63 | Added "This saves $12,345." after approval: "12,345 is not a figure in this plan." Swapping two release dates passed the check, so the README names the limit
- "Without a model, the note still works." | src/changedesk/memo.py:94 | No gateway: "Standard template (no model is connected)." Stub answering 500: "Standard template (the model did not answer)."
- "The change order goes from $0 to $52,000 on each option." | src/changedesk/plan.py:165 | Ticked the box: all three cards showed $52,000
- "**Narrow the releases that slip** is recommended, with 3 release weeks late against 7 for keeping the scope." | src/changedesk/plan.py:218 | Page showed 7, 5 and 3 release weeks late

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- A real model: only the stub gateway was used.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
