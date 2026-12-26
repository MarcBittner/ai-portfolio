# Claims in the README

- "The past cannot be repaired." | tests/test_engine.py:76 | a passing reading in January leaves the empty October to December window "missed"; test and page
- "Some figures cannot be hurried." | src/fouraudits/engine.py:48 | 279 days on 20 December reach 365 on 16 March, whatever the days for a fix; test_kept_logs_cannot_be_hurried
- "multifactor sign-in on the build farm needs 60 days" | src/fouraudits/sample.py:30 | 4 January plus 60 days is 5 March, after 22 February
- "One week clears the encryption fix, and the kept logs reach 365 days on the same day." | tests/test_engine.py:213 | 11 January plus 70 days is 22 March; 271 days on 18 December plus 94 is 365 on 22 March
- "The calendar shares exports and keeps a week in hand." | tests/test_engine.py:172 | an audit window that opens one day before another audit gets its own export; the smallest set of dates is searched by brute force in test_no_smaller_set_of_dates_exists
- "A CMMC gap may wait on a plan only if it costs one point, or is the encryption practice, the fix lands within 180 days, and the score is 88 or more." | tests/test_engine.py:101 | a fix of 229 days may wait on the plan, one of 230 days may not
- "All four audits can go ahead on these dates." | web/src/words.test.ts:35 | pressed in the sample; the sentence is held back when a control has no reading
- "Ask once for all four audits" | src/fouraudits/engine.py:169 | the heading of the calendar; the sample needs 49 exports instead of 86, and one export serves all four in test_one_export_serves_every_audit_whose_window_is_open
