# Claims in the README and what backs them

- "Dates and numbers in a model's note are checked." | src/launchload/note.py:48 | `tests/test_note.py`: wrong date, ISO date, another launch's date, wrong share, number as a word, missing launch
- "Patients come before money." | src/launchload/engine.py:169 | `test_score_puts_the_law_first_then_patients_then_money`
- "No prescription is late." | src/launchload/sample.json:1 | `test_the_guided_path_failure_and_recovery` checks 21,473, 0, the dates and the $464,140 on the sample
