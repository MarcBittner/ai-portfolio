# Where the README's sentences come from

Each line names the sentence, the code behind it, and what was run to test it.

- "**Really solved** for Agent A settles at 75%." | src/rewarddesk/review.py:467 | `test_ruling_reverses_which_agent_is_better`; by hand: runs 01, 02 and 03 did the task, run 04 left the return open, run 05 is not counted, so 3 of 4
- "Do the same for **Wrong work earns full reward** (two runs refunded twice) and **Doing nothing is paid**." | src/rewarddesk/samples/1-returns-desk.yaml:104 | `test_double_payment_probe_and_runs_are_one_finding`; runs 07 and 08 each call `issue_refund` twice
- "Three holes open." | src/rewarddesk/review.py:399 | after the guided path, Remove customer_told was pressed in a browser: three problems appear
- "After a ruling and the fix, all six runs solve it, so it stays on hold as too easy." | src/rewarddesk/review.py:426 | `test_fixing_the_hidden_code_shows_the_task_is_too_easy` and the same path in a browser
- "**Contractor access cleanup** passes at once." | src/rewarddesk/samples/2-access-cleanup.yaml:1 | `test_clean_submission_is_approved_and_a_retried_timeout_counts`
- "The app scores the runs and probes again and refuses the change if it pays new wrong work or refuses new correct work." | src/rewarddesk/fixes.py:151 | `test_model_change_that_pays_wrong_work_is_refused`, and a local gateway that proposed to remove the check
- "**It works without a model.**" | src/rewarddesk/fixes.py:222 | the container ran without an address, with a dead address and with a gateway that never answers; rules took over each time
- "The app replays the reference solution with one step skipped, done twice, or given one wrong value." | src/rewarddesk/review.py:187 | `test_double_payment_probe_and_runs_are_one_finding`, `test_removing_the_strict_check_opens_another_hole`
- "If only wording differs, or a check wants something the prompt does not mention, the run waits for a ruling." | src/rewarddesk/review.py:292 | `test_wording_the_prompt_never_gives_is_evidence_not_a_verdict`
- "A new prompt cannot, so changing it marks them stale." | src/rewarddesk/review.py:351 | `test_changing_the_prompt_makes_stored_runs_stale_but_changing_a_check_does_not`
- "**Limits:** 200 KB per task, 60 runs, 20 checks, 80 probes, 1000 rows." | src/rewarddesk/spec.py:69 | `test_a_database_that_is_too_large_is_refused`; the other limits are constants in `spec.py`, `review.py` and `sandbox.py`
- "**Tests:** rewards for the first two samples were worked out by hand." | tests/test_review.py:32 | `test_rewards_match_the_hand_worked_table` and `test_clean_submission_is_approved_and_a_retried_timeout_counts`; checked again by hand: run 04 earns 0.4 + 0.2 + 0.1 = 0.70, and 0.6 / 0.9 = 0.67 after the fixes
