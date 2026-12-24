# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**The forecast is calculated, not typed.** It comes from effort, team size and what the work waits on, and no model takes part. The effort is still a human estimate, and the rule is simple: one item at a time per team, in whole weeks." | src/commitboard/rules.py:9 | Moved engineers in the page and compared the weeks with effort divided by team size. Read the update calls: none sets a status.
- "**A late item delays the work that needs it.** This holds across teams: one slow item puts two others in danger in the sample data. The links between items are fixed, and the page cannot edit them." | src/commitboard/rules.py:27 | Read the page after a reset: the record sync is late, the reminders wait on it and the outcome report waits on the reminders. With one engineer fewer on the sync, all three moved later.
- "**A new date that would miss again is refused.** The date must also be later than the old one. A staffing change made afterwards can still turn it into a miss." | src/commitboard/api.py:98 | Posted week 12 with a forecast of week 14: refused, "would miss again". Posted week 10 for a week 10 promise: refused. Then agreed week 11, moved an engineer away, and the row showed "Will miss" again.
- "**The model writes the notice, and code checks it.** The draft must name the work, give both weeks and put no other number after the word "week". A failed draft, or no reply, gives a standard text. The check does not follow the meaning: a draft with the two weeks swapped and one with an invented reason both passed in a test." | src/commitboard/ai.py:13 | Stand-in gateway replies in the page: an extra week, no title and "has shipped" were rejected, HTTP 500 gave the standard text. Swapped weeks and an invented reason were accepted, which are the limits named.
- "Three of eight commitments show **Will miss**, and the **Why** column gives the reason." | src/commitboard/api.py:47 | Read the board after a reset: 3 of 8 rows.
- "No commitment shows **Will miss** now, and three show **At risk**." | src/commitboard/rules.py:29 | Did step 3 in the page: 0 will miss, 3 at risk.
- "Both counts at the top go down by one." | src/commitboard/api.py:49 | Did step 5 in the page: 2 to 1 systems, 3 to 2 people.
- "Promised week, forecast week, status and reason for eight pieces of work, worst first" | src/commitboard/schema.sql:27 | Counted 8 rows in the page.
- "The engineers in five teams, and a move of one engineer that updates the forecasts" | src/commitboard/schema.sql:24 | Counted 5 teams in the page.
- "Six systems, who owns them, and whether their documents are out of date" | src/commitboard/schema.sql:51 | Counted 6 rows in the page.
- "Ten people and their goal for the quarter" | src/commitboard/schema.sql:39 | Counted 10 rows in the page.
- "The app deletes and refills its tables at each start, so give it a database of its own." | src/commitboard/__main__.py:7 | Read db.reset() and the DROP TABLE line in schema.sql. Restarted the app: sample data was back.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port, with PostgreSQL 16).
- A real model: no gateway is reachable from here. A local stand-in gateway gave the replies listed above.
- `pytest -q`: 13 passed. `npm test`: 2 passed. The printed command block was run from a fresh copy of the folder.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
