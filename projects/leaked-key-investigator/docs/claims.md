# Claims

- "The search follows credentials the intruder made." | src/keyir/investigate.py:36 | pressed v3 on the live page; timeline shows the event issued by e07 linked by its new key
- "Containment is tested against the answer key." | src/keyir/investigate.py:118 | unticked all but the first step and pressed Test containment: 3 ways left
- "A harmless case is in the set." | src/keyir/world.py:89 | live: hotel case verdict benign, graded correct
- "Log note text does not steer the search." | src/keyir/investigate.py:26 | read matches, explained and live.run prompt; neither uses note; pytest test_text_in_a_log_line_does_not_change_the_verdict
- "The detection rule is scored on the same cases." | src/keyir/detection.py:20 | live detection table: 18 h 4 min, 2, 4, 5 min earlier, hotel case quiet
- "On the first case that is 18 hours 4 minutes before the alert, and on the other three intrusions 2 to 5 minutes before." | src/keyir/detection.py:25 | live detection table
- "The first investigator, v1: search the leaked key, is graded as having missed 3 of 7 intruder events." | src/keyir/evals.py:7 | live: pressed Investigate
- "The page lists three ways the intruder is still in." | src/keyir/investigate.py:104 | live containment test

## Not run

None. All Try it steps were pressed on the live address.

## Pictures

pending
