# Claims in the README

- "A model answer is thrown away unless the claim has that edit open." | src/denialplanner/ai.py:47 | tests/test_ai.py covers a fix class with no matching edit, an invented fix class, an invented field and a field no open edit sits on; against the running container with a stub gateway that answered "npi" on a claim whose only open edit was coverage, the panel showed "Model answer dropped"
- "With no gateway, or one that does not answer, the table answers." | src/denialplanner/ai.py:104 | container with no LLM_GATEWAY_URL and container with LLM_GATEWAY_URL=http://127.0.0.1:9/dead: POST /api/claims/1/triage answered 200 with source "Reason code table (no model)" both times
- "Bulk work applies only a correction the practice already holds." | src/denialplanner/api.py:316 | POST /api/batches/work on CO-16 N382 (fix class coverage) answered 422 "never applied in bulk"; the NPI batch wrote only rendering_npi from providers.npi, audited as "from the provider directory"
- "Nothing is resubmitted while an error-level edit stands." | src/denialplanner/api.py:247 | POST /api/claims/4/resubmit answered 409 COVERAGE_IDENTITY while the edit stood, 200 after the coverage was corrected, 409 "already resubmitted" on the second press
- "`_resubmit` re-runs every edit and the appeal window at the moment of submission, so a stale screen cannot push a bad claim out." | src/denialplanner/api.py:248 | the bulk run held C49232 with WINDOW_CLOSED even though the board had listed it; _resubmit calls _edits(claim, today) on the row it has just re-read
- "The limit: with no sign-in, any visitor may make a biller's decisions." | src/denialplanner/api.py:1 | the app has no authentication code at all; two parallel bulk calls from different keys both acted
- "A repeat returns the first answer with `replayed: true`." | src/denialplanner/api.py:299 | two POSTs with Idempotency-Key "demo-1" returned the same applied list, the second with replayed true; a third without the header answered 422

## Numbers
- $846.18 and $5,641 per hour for C49201 on docs/screenshot.png | src/denialplanner/score.py:34 | worked by hand from the board: the practice overturned 141 of 212 appeals on CO-16, so 0.6651 x $1,284.00 allowed less 9 min at $52.00/h = $846.18, and $846.18 / 0.15 h = $5,641
- $96.87 and $1,453 per hour for C49223 on docs/screenshot.png | src/denialplanner/score.py:34 | worked by hand: 43 of 48 appeals on CO-16 N290 overturned, so 0.8958 x $112.00 less 4 min at $52.00/h = $96.87, and $96.87 / 0.0667 h = $1,453
- $22,637 in the plan and $21,073 left over on docs/screenshot.png | src/denialplanner/score.py:107 | they add to $43,710, which is the Window closing ($2,749) plus Workable ($40,960) tiles to the dollar
- 43 of 48 appeals (90%) | src/denialplanner/store.py:106 | the reason_codes row for CO-16 N290 holds appeals_worked 48 and appeals_overturned 43; score.overturn_rate divides them
- $188.24 and $2,824 per hour | tests/test_score.py:40 | the same formula is worked by hand in test_a_small_fast_claim_outranks_a_large_slow_one

## Pictures
- docs/detail.png was taken with a stand-in gateway that answers the npi fix class, so the check can be seen dropping an answer the claim has no edit for. With no gateway the same panel reads "No model gateway is configured" and the reason code table answers.

## Not run
- Nothing. The Dockerfile was built and run with --memory 256m, and the Try it steps were walked against that container with a browser and with curl.
- The image was built from a copy of the Dockerfile with the session's proxy CA added, because pip and npm in the build container do not trust it. Nothing else in the file was changed.
