# Claims in the README and what was run

- "The first firm says **Do not go live**, with 36 breaches." | tests/test_api.py:27 | the test, and by hand: WS-4471 2 people x 4 documents, WS-4560 8 x 3, D-20603 4 x 1; 8 + 24 + 4 = 36
- "154 export rows are cut down to the 10 that still give the wrong answer, with the firm's names replaced." | src/wallgate/repro.py:21 | pressed in the container at 1360 and 390 px; by hand: 154 is the CSV data rows plus the log lines of the first sample
- "Breaches rise from 36 to 44: more documents arrive before the wall works." | src/wallgate/fixes.py:78 | test_the_launch_sample_from_hold_to_go; by hand: D-20415 to D-20418 arrive, 2 people are screened only through a group, 2 x 4 = 8
- "Set **Missing access you accept (%)** to 1." | tests/test_api.py:27 | the same test with missing_pct=1; in the browser: 12 of 255 are missing, 4.71%
- "Go, go without some workspaces, or do not go, from four rules and two limits you set" | src/wallgate/gate.py:74 | tests/test_gate.py; four rules are listed on the screen
- "Edit the ten files or load your own" | src/wallgate/bundle.py:19 | counted: eight CSV files, connector.json and sync.jsonl; edited, emptied and loaded files in the browser
- "**The model never decides access.**" | src/wallgate/ticket.py:92 | compare() and shrink() run before the model is asked; its text can only replace the variable summary. test_model_text_is_checked; a stub model in the container
- "A silent model costs a wait of about 12 seconds." | src/wallgate/ticket.py:31 | the timeout in the call; test_model_down_gives_the_rule_text; a dead address in the container gave the rule text, a silent one after 12.0 seconds
- "If its answer differs, no ticket is written." | src/wallgate/repro.py:113 | tests/test_fuzz.py calls it on up to 2 faults in each of 150 random firms
- "A wall that began longer ago than your limit and is still not in the library's copy fails the rule." | src/wallgate/access.py:219 | test_a_wall_the_library_has_missed_for_too_long_fails_the_timing_rule; by hand: 2 Dec 16:20 to 3 Dec 08:00 is 15.7 hours
- "2 MB per request, and 20,000 pairs of people and documents." | src/wallgate/main.py:20 | test_refusals, test_too_many_pairs_are_refused_before_the_work_starts; 197 people x 99 documents took 5 seconds at half a CPU
- "three invented firms in `src/wallgate/samples`." | src/wallgate/main.py:21 | counted
- "cases worked out by hand, and 150 random firms compared with a second version of the access rule." | tests/test_fuzz.py:83 | pytest -q
