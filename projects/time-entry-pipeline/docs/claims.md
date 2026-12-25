# Claims

Local runs: `pip install -e '.[dev]'`, `pytest` (20 passed), `python -m timeentry.evaluate --gate` (PASS). Live: headless Chromium, 2026-12-24.

- "Code works out the time." | src/timeentry/pipeline.py:89 | read round_up and group; live run gave 5.4 hours from 305 active minutes
- "A stretch ends when the matter changes, at a non-billable or unplaced event, or after a gap over 15 minutes." | src/timeentry/pipeline.py:111 | read group()
- "Its active minutes are rounded up to six-minute steps." | src/timeentry/pipeline.py:89 | live entry 63 min became 1.1 h
- "The model does not set minutes." | src/timeentry/pipeline.py:89 | read: describe returns text only
- "Unclear events are left for a person." | src/timeentry/pipeline.py:14 | live Needs review row on the sample day
- "A matter needs a keyword score of 3 or more, 2 ahead of the next." | src/timeentry/pipeline.py:14 | read attribute_event
- "A close neighbouring event can settle it too." | src/timeentry/pipeline.py:64 | read attribute()
- "A confident score can still be wrong." | src/timeentry/evaluate.py:54 | eval: wrong_assign_rate 0.0367
- "The model's line is checked." | src/timeentry/describe.py:74 | live entries rejected for a number not in the activity
- "A rule-built line replaces it when a simple check finds it over 30 words, sees a second sentence, or cannot find a capitalised word or a number in the activity or matter name." | src/timeentry/describe.py:58 | probe validate(): two sentences, 9999 and "Zed" rejected
- "The check misses some cases, and invented facts in ordinary words pass." | src/timeentry/describe.py:58 | probe validate() accepted "Filed the appeal and settled the case."; second reader found punctuation, decimal and accented-name gaps
- "A suggestion must name a listed matter." | src/timeentry/describe.py:97 | read propose_matter; live suggestion 2024-TX-0188
- "A reply is used when it contains exactly one of the offered matter ids." | src/timeentry/describe.py:97 | read propose_matter
- "A suggestion changes the hours only after you press Accept." | src/timeentry/static/index.html:66 | live: hours moved from 5.4 to 5.5 after Accept
- "Eval: 60 seeded days, 1,368 events." | src/timeentry/evaluate.py:11 | eval output: days 60, events 1368
- "It gives the wrong matter to 3.7% of the events it assigns, assigns 97.6% without review and recovers 94.7% of the billable hours in the answer key." | src/timeentry/evaluate.py:54 | eval output: 0.0367, 0.9759, 0.9474

- "Gate: `--gate` fails the run if wrong assignments pass 4%, coverage or recovered hours fall under 90%, an exactly matched entry is off by more than 6 minutes, or it runs under 20,000 events a second." | src/timeentry/evaluate.py:12 | read GATE and gate(); `--gate` run printed PASS

## Not run

- Run with `--port 8080`: run on port 8125 instead.

## Pictures

Pending.

## Unsure

The repository lists this demo as taken down on 2026-12-20; the address still served the app on 2026-12-24.
