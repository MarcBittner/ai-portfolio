# Claims in the README and what backs them

- "Code writes the dates, the totals and the request in the note." | src/launchload/note.py:100 | `test_dates_totals_and_the_request_come_from_the_plan_whatever_the_model_adds`, and `test_a_wrong_line_is_refused` with swapped dates, a month name, a wrong share and a number as a word
- "Patients come before money." | src/launchload/engine.py:169 | `test_score_puts_the_law_first_then_patients_then_money`
- "No prescription is late." | src/launchload/sample.json:1 | `test_the_guided_path_failure_and_recovery` checks 21,473, 0, the dates and the $464,140 on the sample
- "Press **Reset sample data**. Today's list would leave 21,473 prescriptions late: **Insurance claim** passes its limit in the week of 26 Apr." | src/launchload/engine.py:154 | worked out by hand: 2,128 + 6,432 + 12,913 waiting in the weeks of 26 Apr, 3 May and 10 May
