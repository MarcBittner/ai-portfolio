# Claims in the README

- "Press Teach the sheet from all 6 missed." | src/pilotgate/reader.py:117 | tests/test_rules.py test_the_guided_path_on_the_sample, and the path pressed in Chromium at 1360 and 390 px
- "Practice misses fall to 0." | src/pilotgate/reader.py:117 | tests/test_rules.py test_the_guided_path_on_the_sample, and the path pressed in Chromium at 1360 and 390 px
- "Held-back misses stay at 7, so the decision stays "Not yet"." | src/pilotgate/judge.py:112 | tests/test_rules.py test_the_guided_path_on_the_sample, and the path pressed in Chromium at 1360 and 390 px
- "Held-back misses fall to 3." | src/pilotgate/reader.py:36 | tests/test_rules.py test_the_guided_path_on_the_sample, and the path pressed in Chromium at 1360 and 390 px
- "Press Open the held-back letters, then Teach the sheet from all 3 missed." | web/src/flow.ts:31 | tests/test_rules.py test_the_guided_path_on_the_sample, and the path pressed in Chromium at 1360 and 390 px
- "The opened letters are practice now, and 16 fresh ones take their place." | web/src/flow.ts:31 | tests/test_rules.py test_the_guided_path_on_the_sample, and the path pressed in Chromium at 1360 and 390 px
- "The decision becomes "Shadow run only", with 49 more letters to pass." | src/pilotgate/judge.py:37 | tests/test_rules.py test_the_guided_path_on_the_sample, and the path pressed in Chromium at 1360 and 390 px; by hand 0.95^59 = 0.0485, so 59 - 10 = 49
- "It also says that no AI model has read these letters yet." | src/pilotgate/playbook.py:29 | tests/test_api.py test_playbook_says_when_no_model_was_tested
- "One of five answers, the reason, and the next step" | src/pilotgate/playbook.py:4 | counted: Not yet, Shadow run, Release with spot checks, Do not build, Cannot be judged
- "The gate uses the exact 95% upper limit on the miss rate." | src/pilotgate/judge.py:26 | tests/test_rules.py test_upper_bound, 0 and 1 miss in 10 worked by hand
- "With no miss in 10 that is 26%, so it allows a shadow run only." | src/pilotgate/judge.py:125 | tests/test_rules.py test_upper_bound: 1 - 0.05 ** 0.1 = 0.2589 by hand
- "Letters go out in batches of 8 with 45 seconds for the whole run." | src/pilotgate/model.py:12 | read model.py; a stub gateway in the container answered 49 letters in 7 calls
- "The server reads them per request and writes nothing." | src/pilotgate/main.py:1 | docker diff after the guided path in the browser lists no file
- "Data: 48 letters in three sets of 16." | src/pilotgate/sample.py:10 | tests/test_rules.py test_sample_letters_are_sound; sets counted with /api/sample
- "Own letters: at most 200." | src/pilotgate/main.py:15 | 201 letters posted to /api/letters answer 422
