# Claims

- "The verdict is HOLD with a score of 50." | src/ddi_desk/design.py:78 | pressed the quote design in the live app: HOLD, score 50
- "The verdict is a fixed rule." | src/ddi_desk/design.py:79 | design.review on the three samples
- "A critical finding, or three high ones, means HOLD, and the same facts give the same verdict." | src/ddi_desk/design.py:79 | design.review on samples; no random or clock input in the code
- "The limit: it judges ten named facts that it is handed." | src/ddi_desk/design.py:17 | counted CHECKS; the API takes a facts object
- "A finding shows where it came from." | src/ddi_desk/design.py:70 | live app showed "idempotency_key = False"
- "A code comment gives a line number, except "no test", which covers the whole change." | src/ddi_desk/codereview.py:65 | charge sample: lines 2, 3 and "whole diff"
- "The code rules are text patterns that do not tell removed lines from added ones, so both get comments." | src/ddi_desk/codereview.py:61 | a "-" line with requests.get was flagged
- "An unknown log is not guessed at." | src/ddi_desk/incident.py:70 | log with "disk full" gave No known pattern
- "The limit: there are three patterns, matched against the message text, and the first in the list wins." | src/ddi_desk/incident.py:63 | a log with a retry line and a pool error was called a retry storm
- "No model and no outside service." | src/ddi_desk/api.py:1 | read each module: no network, model or database import
- "Plain Python does the judging, and the server keeps nothing between requests." | src/ddi_desk/api.py:39 | read the routes: each computes from its body only
- "Lines in another format are skipped." | src/ddi_desk/incident.py:51 | read the loop; non-matching lines are not appended
- "Score: critical counts 3, high 2 and medium 1." | src/ddi_desk/design.py:4 | read SEV

## Not run

Nothing: the Try it steps were run on the live address and the Run it commands on a copy.

## Pictures

pending

## Unsure

none
