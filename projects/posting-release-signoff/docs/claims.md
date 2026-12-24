# What backs the README

Each line: the sentence, where the code is, what was run.

- "**The database decides, not the model.**" | src/postdrill/repair.py:161 | pytest `test_model_repair_that_fails_the_drill_falls_back_to_rules`: a model that says "Now completely safe" about a failing file is thrown out
- "**A model's repair must pass every case.**" | src/postdrill/repair.py:161 | break attempts: a repair that skips deposit DEP-7001 was thrown out with 290 failing cases. One that hard-codes the opening balance was accepted, so the README says that the drill knows one opening balance
- "**A model's repair may not drop a table or the announcement.**" | src/postdrill/repair.py:155 | break attempts: without `PUBLISH` and without `processed_event`, both thrown out. pytest `test_a_wrong_proposal_is_thrown_out`
- "**It works without a model.**" | src/postdrill/repair.py:123 | browser walk with `LLM_GATEWAY_URL` unset and with a dead address. Column rename gets no repair, and the README says so
- "**Isolation is measured.**" | src/postdrill/engine.py:409 | pytest `test_key_without_institution_drops_the_other_banks_deposit`: the second institution ends at $1,000.00, alone it ends at $1,090.00
- "It is refused: 56 cases still post a deposit twice." | src/postdrill/report.py:121 | browser walk, round 2, rolling deploy: "56 of 464 cases break this"
- "**The shortest way to break it** replays one deposit until account 20417 shows $1,500.00 instead of $1,250.00." | src/postdrill/engine.py:278 | by hand: 1,000 + 250 + 250 = 1,500 and 1,000 + 250 = 1,250. The replay shows both
- "Set **Deposits arriving a minute** to 1400: the pause is too long, so that plan is on hold too." | src/postdrill/report.py:31 | by hand: 1,400 x 12 = 16,800 wait, and 12 x 1,500 / (1,500 - 1,400) = 180 minutes, over the limit of 45. The page shows the same
