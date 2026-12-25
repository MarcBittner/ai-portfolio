# Claims checked for the README

- "The cause card and the fix come from rules: a cause is named when exactly one of four explanations passes all its checks." | src/radoncall/diagnose.py:51 | diagnose() on the five incidents gave four causes and "unproven" for INC-5, as the test expects.
- "All five rules fail." | src/radoncall/review.py:104 | pressed Try a bad draft on the live demo: five fails.
- "Five rules cover identifiers, blame, cited events, figures and an owning team." | src/radoncall/review.py:65 | read check(); same five rows on the live demo.
- "The lists are short and matched as written: "Priya messed this up" passes, and so does a cost written in words." | src/radoncall/review.py:65 | verdict() on the template plus each sentence: can_file True.
- "It clears only those fields, so other identifiers stay." | src/radoncall/review.py:28 | redact() on a message with a record number in PID field 4 and a name in an OBX line kept both.
- "An empty box is refused." | src/radoncall/diagnose.py:70 | pressed the button with an empty box on the live demo: refused; with a name: simulated.
- "Paging on causes pages 19 times, 17 of them falsely, and misses one incident of three." | src/radoncall/alerts.py:75 | alerts.compare() and the live table: 19 pages, 17 false, 2 of 3.
- "Paging on late reports pages 3 times and catches all three." | src/radoncall/alerts.py:75 | alerts.compare() and the live table: 3 pages, 3 of 3.
- "On that invented day it catches three of three incidents with no false page." | src/radoncall/alerts.py:75 | compare(): 3 of 3, 0 false.
- "Averaged over the incidents each way caught, it takes 6 minutes to page against 4." | src/radoncall/alerts.py:72 | compare(): mean minutes to page 6.0 against 4.0.
- "11 labelled cases for the causes and the review rules" | src/radoncall/evaluate.py:14 | evaluate() returned 11 of 11.

## Not run

Nothing in Try it was skipped. All steps were pressed on the live demo, where a small model drafted a review.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
