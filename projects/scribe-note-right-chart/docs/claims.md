# Claims in the README

- "The EHR says "accepted" even when a note lands on the wrong visit." | src/rightchart/ehr.py:61 | tests/test_rules.py, account number case: answer AA, note on the first visit of the series
- ""Accepted" is not "right"." | src/rightchart/engine.py:282 | replay without a visit list: outcome "unchecked", no advice
- "Doubt goes to a person." | src/rightchart/engine.py:306 | tests/test_rules.py: two visits fit, held; window 15, one wrong visit fits, misfiled
- "Facts before rules." | src/rightchart/engine.py:325 | tests/test_rules.py: a time zone that holds every note is not advised
- "A repair can stop halfway." | src/rightchart/repair.py:33 | tests/test_day_one.py: line lost at each of the 18 messages, then carried on; each note in one place
- "Signed notes are left alone." | src/rightchart/repair.py:17 | tests/test_day_one.py: N18 is in the list for people and has no message
