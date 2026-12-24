# What backs the README

- "FedRAMP on-call is woken 7 nights a week, and one slot in the week of January 18 is empty." | tests/test_api.py:33 | pytest; recounted from the CSV files by a separate script: 28 FedRAMP nights in 4 weeks is 7
- "The replay shows 14 real pages that would never be sent, and nobody paged for INC-2226." | tests/test_api.py:39 | pytest; by hand: 8 + 2 + 1 + 1 + 2 real pages on the five noisiest alerts is 14
- "FedRAMP drops to 1.5 nights." | tests/test_api.py:52 | pytest; by hand: 6 nights left (3 + 1 + 2) over 4 weeks is 1.5
- "149 pages become 39." | tests/test_api.py:52 | pytest; by hand: 1 + 5 + 0 + 8 + 0 + 2 + 13 + 0 + 8 + 2 is 39
- "A change passes only if no real page in the log is lost, late for its severity, or hidden behind an earlier page that was noise, less severe or already over." | src/oncallplan/replay.py:47 | pytest: one hand-worked case for each way to fail
- "The log cannot show failures that have not happened yet." | src/oncallplan/replay.py:26 | read: the replay sees only the pages it is given
- "For the sample database alert, none of the 39 settings tried is both safe and quieter." | src/oncallplan/replay.py:9 | 5 holds x 4 groupings x ticket or page, less no change, is 39; the sample returns no recommendation for rds-cpu-high
- "A sign-off covers one change." | tests/test_api.py:134 | pytest: signed for 30 minutes, changed to 60, blocked again; the same in a browser
- ""Nobody can take it" is a solver result." | src/oncallplan/rota.py:117 | pytest; when the solver stops early the screen says "left empty" instead
- "Code refuses a model draft with a new number or date, an alert or engineer the facts do not name, or a missing gap week." | tests/test_api.py:193 | pytest; a fake model that added a number was refused in the container
- "If a draft is refused or no model answers, the screen shows a rule-based note and says so." | tests/test_api.py:88 | container with a dead address, status 500, HTML instead of JSON, and no answer: rule-based note, 15 seconds at most
- "Limits: 3,000 pages, 60 alerts, 30 people, 120 days of log, 8 schedule weeks, 1 MB per request." | src/oncallplan/parse.py:12 | largest log sent 24 times, 8 at once, to the container at 256 MB: all answered, 137 MB peak
