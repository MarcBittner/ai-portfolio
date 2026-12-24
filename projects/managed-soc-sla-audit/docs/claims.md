# What backs the README

Each line: the sentence, where the code does it, what was run.

- "Read the top line: the provider reports 96.6% in time, the contract clock says 84.5%." | src/slaaudit/review.py:60 | by hand: 56 of 58 reported met is 96.55%; minus 8 contested plus 1 in their favour is 49 of 58, 84.48%; test_the_guided_path
- "It took 7 h 57 min, because the provider stopped its clock with no question on record." | src/slaaudit/clock.py:126 | by hand: alert 03:05, phone call 11:02 UTC, no question_received row in events.csv; test_the_guided_path
- "The case is withdrawn, and the credit falls from 5,700 to 3,800 USD." | src/slaaudit/review.py:61 | by hand: 38,000 x (10% + 5%), then 38,000 x 10% because high severity is back at 18 of 20, its 90% target; test_the_guided_path and in the browser
- "The team's 3 hours a week now go to three alert types, and AI assistant granted drive access drops out." | src/slaaudit/plan.py:37 | test_the_split_moves_with_cover_and_automation and in the browser
- "It names the seven cases still contested, the one in the provider's favour, and the credit." | src/slaaudit/brief.py:48 | pressed in the browser after step 3, letter read line by line
- "The model does not judge a case." | src/slaaudit/main.py:55 | read every caller of ai.gateway: only the reply reader and the letter; test_a_reply_changes_no_ruling_until_it_is_confirmed
- "Each row needs an exact quote that holds the time and, for an escalation, the channel, under the right case number." | src/slaaudit/reply.py:62 | test_what_the_model_claims_must_be_in_the_text, eight false rows; a test model that invented a sentence for MC-1139 had it dropped
- "It counts only after a person finds the same event in their own record." | src/slaaudit/clock.py:281 | test_the_providers_later_proof_waits_for_our_own_record
- "A model's letter is refused if it leaves out a contested case, gives a case a figure that is not its own, or uses a word from a list of accusing and legal terms." | src/slaaudit/brief.py:65 | test_a_draft_that_strays_from_the_audit_is_refused and test_a_figure_on_the_wrong_case_is_refused; the second failed before the check was tightened
- "Word rules read the reply and a plain letter is used." | src/slaaudit/brief.py:100 | container with LLM_GATEWAY_URL unset and with a dead address
- "Limits: 1,000 cases, 12,000 events and 60 alert types a month." | src/slaaudit/records.py:34 | read; 60 is MAX_TYPES in src/slaaudit/plan.py
- "One incident or critical alert rules it out." | src/slaaudit/plan.py:48 | test_an_incident_we_cannot_time_still_keeps_the_type_open and test_a_case_raised_to_critical_counts_as_critical; both failed before the fix
- "The preset 20% is high because one month holds few cases." | src/slaaudit/plan.py:24 | by hand: 16 quiet cases give 1 - 0.05^(1/16) = 17%; a 5% limit would need 59
