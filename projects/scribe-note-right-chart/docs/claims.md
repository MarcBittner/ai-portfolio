# Claims in the README

- "The EHR says "accepted" even when a note lands on the wrong visit." | src/rightchart/ehr.py:63 | tests/test_rules.py, account number case: answer AA, note on the first visit of the series
- "It says "HOLD": the EHR accepted 20 of 28 notes, and 6 of those are misfiled." | tests/test_day_one.py:18 | counted by hand from the schedule: N03, N08, N24 wrong patient, N15, N18, N20 wrong visit
- "Misfiled notes fall from 6 to 4." | src/rightchart/engine.py:346 | pressed in the browser at 1360 and 390 px
- "1 misfiled note is left." | src/rightchart/engine.py:346 | pressed in the browser at 1360 and 390 px
- "The stamp turns to "GO": 24 notes file themselves and 4 wait for a person." | tests/test_day_one.py:25 | by hand: N03, N08 and N24 have no pick and more than one visit that fits, N06 has the last patient still picked
- "The line is lost on purpose: message 4 gets no answer." | tests/test_day_one.py:59 | 3 confirmed, 1 unknown, 14 not sent
- "Now 27 notes are on the right visit and 1 signed note waits for health records." | tests/test_day_one.py:59 | counted from what the stand-in EHR holds
- "It is "HOLD" again: the narrower gap hides the second visit that fits, so one note is misfiled." | tests/test_day_one.py:38 | N24 at 10:31: the 10:00 slot is 31 minutes away, only 10:20 is left
- "Tries 16 setting changes one at a time and shows what each fixes and costs" | src/rightchart/engine.py:355 | 4 visit fields, 1 clinician field, 2 rules, 4 gaps, 5 time zones
- "Five settings, and how many notes the clinic can file by hand" | src/rightchart/engine.py:25 | counted on the page
- ""Accepted" is not "right"." | src/rightchart/engine.py:290 | replay without a visit list: outcome "unchecked", no advice
- "Doubt goes to a person." | src/rightchart/engine.py:310 | tests/test_rules.py: two visits fit, held; window 15, one wrong visit fits, misfiled
- "Facts before rules." | src/rightchart/engine.py:334 | tests/test_rules.py: a time zone that holds every note is not advised
- "A repair can stop halfway." | src/rightchart/repair.py:64 | tests/test_day_one.py: line lost at each of the 18 messages, then carried on; each note in one place
- "Signed notes are left alone." | src/rightchart/repair.py:24 | tests/test_day_one.py: N18 is in the list for people and has no message
- "A note lists the 20 nearest visits that fit." | src/rightchart/engine.py:31 | tests/test_rules.py: 100 visits fit, 20 listed; a day at all limits answered in a container with 256 MB
- "hand-worked cases, and a line lost at each of the 18 repair messages." | tests/test_day_one.py:72 | pytest -q
