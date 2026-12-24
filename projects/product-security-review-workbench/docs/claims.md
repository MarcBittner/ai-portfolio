# Claims checked

- "Each finding quotes its trigger." | src/psrw/review.py:96 | review of the first sample on the page quoted a sentence for each of four gaps
- "The limit: a control is also found by keyword, so \"There is no ownership check\" counts as addressed." | src/psrw/review.py:97 | review of "Invoices are read by invoice id. There is no ownership check." gave T01 addressed
- "A model summary is checked for ids and digits." | src/psrw/review.py:127 | test_narration_check passed
- "A group needs three or more reports of one class, from two or more services, and a listed fix for the class." | src/psrw/triage.py:136 | test_systemic_class_needs_three_reports_and_two_services passed
- "The eval compares its scores with a baseline." | src/psrw/evaluation.py:80 | python -m psrw.evaluation printed gate: PASS
- "For example, the word \"platform\" can count as a database control, because it contains `orm`." | src/psrw/data/threats.json:1 | review of "Users build a custom report query on the platform." gave T11 addressed
- "15 threats" | src/psrw/data/threats.json:1 | counted 15 entries

## Not run

- Try it on the live address: the network of this session refuses the host. All steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
