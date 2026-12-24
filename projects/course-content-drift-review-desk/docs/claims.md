# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "The model does not decide what is stale." | projects/course-content-drift-review-desk/src/desk/services.py:28 | Scanned with the gateway unreachable: 9 corrections from 7 lessons. The model is called only from polish() at line 98. test_find_drift_ignores_current_values passes.
- "A model draft without the new value is dropped." | projects/course-content-drift-review-desk/src/desk/services.py:110 | Local stand-in gateway. A reply with 49 instead of 59, a two-line reply and a reply over 400 characters were rejected and the draft before it stayed. Break attempt: "$590 per seat" and "$59 and refunds last 90 days" were kept, so the README names both.
- "A lesson changes when someone presses Approve or **Reset demo**." | projects/course-content-drift-review-desk/src/desk/services.py:71 | Scan, model draft and reject left the lesson body the same (read back through GraphQL); approve changed it. Other than this line, only Reset demo writes lesson bodies.
- "An approval does not overwrite newer text." | projects/course-content-drift-review-desk/src/desk/services.py:69 | test_approve_conflicts_when_lesson_text_moved_on passes. Eight approvals of one card sent at the same time: one accepted.
- "The app works without a model." | projects/course-content-drift-review-desk/src/desk/services.py:105 | Ran steps 1 to 5 with the gateway address closed; the card said "Model unavailable: keeping the rule-based edit".
- "The price sentences are now corrected to 69, and one you had approved at 59 comes back. Reload the page if one is missing." | projects/course-content-drift-review-desk/src/desk/services.py:49 | Did it in a browser: the open price card went from 59 to 69 and a new card showed 59 to 69.
- "The app reads seven lessons and scripts and puts nine corrections in the review queue. The scan runs in the background, so reload the page if fewer than nine show." | projects/course-content-drift-review-desk/tests/test_drift.py:36 | Browser: "9 pending", job result lessons_scanned 7, new_suggestions 9.

- "The check looks for the value as text, so a draft that says 590 passes for 59, and other wrong facts in the sentence pass too." | projects/course-content-drift-review-desk/src/desk/services.py:110 | The stand-in gateway answered "Our Team plan is $590 per seat."; the draft was kept and could be approved.
- "**Tests:** 19 pass." | projects/course-content-drift-review-desk/tests/test_drift.py:16 | pytest -q: 19 passed.
- "Open port 8000 on your machine." | projects/course-content-drift-review-desk/pyproject.toml:1 | Ran the printed commands; gunicorn's own default port answered: /health on 8000 said ok.

## Not run

- The live address: this session's network refuses the host. The steps were done on a local copy in a real browser.
- Step 3 with a real model: no model is reachable from here. A local stand-in gateway gave good and bad replies instead.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
