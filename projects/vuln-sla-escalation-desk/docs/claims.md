# Claims checked for README.md

- "A score in code sets priority." | src/slaesc/engine.py:15 | pytest test_exploited_and_reachable_outranks; live: V-101 score parts add to 99
- "A draft is replaced with a template if it holds digits that are not in the facts sent to the model, or one of a few phrases such as "has been fixed" written with single spaces." | src/slaesc/engine.py:91 | live bad draft rejected for 99; engine.check_note on three drafts
- "The limit: "We fixed it" passes, so do spelled-out numbers, and a right number used wrongly passes too." | src/slaesc/engine.py:91 | engine.check_note("We fixed it yesterday.") returned None
- "For each field of a report, the higher reading is kept." | src/slaesc/engine.py:127 | pytest test_report_text_and_a_fooled_model_cannot_lower_priority; live table with model on the fallback tier
- "A report that mentions "same Wi-Fi" is read as not reachable from the internet, unless the model says otherwise." | src/slaesc/engine.py:109 | triage_report on a report with "public internet" wording plus "same Wi-Fi": rules internet False
- "Only the rescan action marks it closed." | src/slaesc/engine.py:39 | pytest test_owner_claim_does_not_close_but_a_rescan_does; live buttons
- "The second one shows a scripted bad draft being rejected, with the reason." | src/slaesc/api.py:61 | live step 2
- "P1 from 75 points with 3 days, P2 from 55 with 14, P3 from 30 with 45, P4 below that with 90." | src/slaesc/engine.py:21 | read score() and SLA_DAYS
- "at 60% of the deadline the owner's lead is named." | src/slaesc/engine.py:43 | pytest test_warning_comes_before_breach

## Not run

- none of the Try it steps: all five were run on the live address with Chromium

## Pictures

pending

## Unsure

none
