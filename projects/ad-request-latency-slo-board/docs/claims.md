# Claims

- "Traffic, campaigns and bids are invented." | src/adslo/adserver.py:4 | read adserver.py
- "**The model only gives a second opinion.**" | src/adslo/investigate.py:34 | test_model_reply_is_checked; live demo ignored a disagreeing answer
- "**A fix is tried before approval.** It passes if the request drops to 100 ms or less and its check holds" | src/adslo/trial.py:97 | test_only_the_matching_fix_passes; test_apply_needs_a_passing_fix_and_a_name
- "The one-hour and five-minute burn rates must both exceed 14.4." | src/adslo/slo.py:18 | live demo, three-minute spike is not paged
- "**Time no span covers counts.**" | src/adslo/adserver.py:161 | test_throttle_gap_is_time_no_span_covers
- "It passes, keeping 98.0% of revenue." | src/adslo/trial.py:43 | live demo
- "Five simulated situations" | src/adslo/adserver.py:43 | live demo
- "Approval only returns a message. Nothing is rolled out." | src/adslo/api.py:82 | read apply()
- "replays five injected faults ten times each" | src/adslo/evaluate.py:10 | python -m adslo.evaluate: exit 0
- "picks one of four causes" | src/adslo/attribute.py:7 | read CAUSES and parse()

## Not run

- Nothing of the Run it block was skipped; uvicorn was started for a health check.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
