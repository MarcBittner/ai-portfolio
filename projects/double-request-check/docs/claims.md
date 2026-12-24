# What the README says, and where it was checked

- "Open **Last seat in a class** and press **Check every order**. The page says **Do not approve**: 74 of 80 orders break a rule." | tests/cases.test.ts:43 | the test, and the button in a browser against the container
- "Compare all versions" | web/src/App.tsx:129 | pressed in a browser: one line for each of the four booking versions
- "No new rule starts after 30 seconds." | src/fix.ts:24 | read in the code; the three sample fixes took 7 to 21 seconds with half a CPU
- "the server keeps no text you send, and the database log leaves it out." | start.sh:12 | failing queries sent to the container, then its log searched for SELECT: none found
- "A query that returns more than 200 rows is cut off, and one that needs too much memory gets an error." | src/engine/lane.ts:12 | tests/explore.test.ts with ten million rows, and a long string_agg sent to the container with 256 MB: it kept running
