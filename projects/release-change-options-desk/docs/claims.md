# Claims: release-change-options-desk

Run on a local copy with the printed commands (10 tests passed) and a Chromium walk of the page. The model checks were run against a stub gateway that returned chosen text.

- "The model writes only the opening of the note." | src/changedesk/memo.py:103 | Stub opening "Billing slips and we suggest moving minor work." was placed above the template; "It slips by 4 weeks." was rejected; "Dates slip by nine weeks." and "It costs USD52000 more." passed, so the README says so
- "An opening that plays down a delay is rejected." | src/changedesk/memo.py:77 | "No change for you." was rejected; "Everything is fine and stays as planned." passed, so the README names the limit
- "Without a model, the note still works." | src/changedesk/memo.py:94 | No gateway: "Standard template (no model is connected)." Stub answering 500: "Standard template (the model did not answer)."
- "The change order goes from $0 to $52,000 on each option." | src/changedesk/plan.py:165 | Ticked the box: all three cards showed $52,000
- "**Narrow the releases that slip** is recommended, with 3 release weeks late against 7 for keeping the scope." | src/changedesk/plan.py:218 | Page showed 7, 5 and 3 release weeks late
- "Three ways out with dates, estimate at completion, change order and margin. The third shows only a sentence when nothing can move" | src/changedesk/static/index.html:136 | Ran all 16 combinations of the four boxes: the third option is unavailable with no box ticked and with only the supervisor dashboard. The card then has a title and one sentence
- "The note is checked again at approval." | src/changedesk/app.py:63 | Added "This saves $12,345." after approval: "12,345 is not a figure in this plan."
- "A figure in digits that is not among the facts behind the drafted note blocks it, and so does a release date that appears nowhere in the note." | src/changedesk/memo.py:53 | Refused: "$12,345", "$12 345", "USD12345", and a note without the R2 date. Deleting only the forecast date of R1 passed, because the same date stands there as its committed date
- "A figure in words passes. The check does not see a real figure used in the wrong place." | src/changedesk/memo.py:17 | "This saves fifty thousand dollars." passed. Swapping two release dates passed
- "Add an amount that is not in the note, such as $12,345, and press it once more: it is refused." | src/changedesk/memo.py:53 | Refused with the figure named
- "Week counts are cut from the change, but not from the effect on users: for **Add a contractor** it reads '40 hours a week after 2 weeks'." | src/changedesk/memo.py:65 | Printed what the model receives for all 16 combinations: no digit in the change; "40 hours a week after 2 weeks to learn the system" for the contractor

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- A real model: only the stub gateway was used.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
