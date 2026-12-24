# What backs the README

Each line: the sentence, where the code or test is, what was run.

- "The page says 9 client requests are paid and have no project." | tests/test_api.py:24 | pytest; also counted by hand in the LOST block of sample.py: nine lines
- "What the lost requests share names form version 4.12 together with a region or script code in the target language, and two unpaid quotes that will probably be lost next." | tests/test_api.py:32 | pytest; the button pressed in Chromium
- "The project system goes silent on the second new project and the run stops: the project may or may not exist." | tests/test_repair.py:31 | pytest with both kinds of silence
- "The desk asks by deal number, finds the project, sends nothing again and finishes the rest." | tests/test_repair.py:31 | pytest: one project, one invoice and one mail per request at the end
- "Six requests still wait for a person." | tests/test_api.py:48 | pytest and the guided path in Chromium
- "Or open Data and rules, add zh-Hant=ZH-TW to the language map and press Apply rules: one held request becomes safe to repair." | tests/test_checks.py:77 | pytest and the guided path in Chromium
- "The seven exports as CSV to edit, paste or open, the time limits and the language map" | src/paidrequests/tables.py:16 | seven keys counted, each opened on the page
- "Only repairs the records can prove run on their own." | tests/test_checks.py:169 | pytest: hand-made, late, part-paid, unmapped and double cases get no step
- "Below 3 lost requests, or without a clear pattern, the desk says so." | tests/test_cause.py:30 | pytest, with test_breaks_with_nothing_in_common_give_no_cause
- "Access is tested from the client's side." | tests/test_repair.py:60 | pytest; it tests the project query, not a sign-in
- "3000 rows per export and 6 MB per call." | src/paidrequests/tables.py:14 | the size refused in test_a_huge_body_is_refused; nearly full exports timed in test_full_size_exports_answer_in_time
- "Over 100 loose projects for one client and service go to a person." | tests/test_checks.py:206 | pytest
