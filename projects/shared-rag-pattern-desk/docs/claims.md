# Claims in the README, and what was run

The server makes no file to download, so no address ends in .csv, .xlsx, .pdf, .zip or .png.

- "the total rises from 45 to 46 of 54, but the Contracts team drops from 11 to 7 of 12" | tests/test_app.py:38 | pytest, and read on the page after Reset sample data
- "Contracts is back at 11" | tests/test_app.py:174 | pytest, and the two buttons pressed at 1360 and 390 px
- "The owner of the shared parts now gets 2 requests a quarter instead of 14." | tests/test_app.py:174 | pytest; by hand: rights and passage size had one distinct fault each, the word list had 12
- "The total is 53 of 54." | tests/test_app.py:49 | pytest, and the button pressed at both widths
- "**A better total does not excuse a must-pass failure.**" | tests/test_rules.py:140 | pytest; also tried 9 gains against 1 must-pass failure in test_team_verdict
- "**The lookups really run.** `look_up` in `lookup.py` ranks passages with BM25 for each team's questions, once with today's settings and once with the plan." | src/patterndesk/decide.py:116 | pytest; one expected page changed in the questions table changed the count
- "Under 10 questions the app advises a trial, unless the plan repairs a must-pass question." | src/patterndesk/decide.py:10 | pytest test_team_verdict
- "Gains count as clear when luck alone would give them in at most 1 of 10 tries." | src/patterndesk/decide.py:11 | pytest; by hand: 4 gains and 0 losses give 1/16, 3 and 0 give 1/8
- "If the answers hold, a wait of more than a week or a backlog at the end turns the verdict into a bottleneck." | tests/test_app.py:70 | pytest, and 0 owner hours typed on the page
- "**A model may reword a note, code decides if it is shown.**" | tests/test_app.py:144 | pytest; container run with a good reply, a reply with a new number, a dead address and a server that does not answer
- "**Limits:** 8 teams, 120 pages, 120 questions, 400 passages, 400 KB." | src/patterndesk/tables.py:27 | 364 KB of tables sent to a container with 192 MB and half a CPU
- "Two tests run at a time, for at most 6 seconds each." | src/patterndesk/main.py:19 | five large requests at once in that container: each ended with a result or a readable message
- "so a restart loses nothing" | web/src/App.tsx:39 | container stopped and started with own tables open, then Try again and reload
