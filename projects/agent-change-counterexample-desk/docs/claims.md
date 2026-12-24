# What backs the README

Each line: the sentence, where the code is, and what was run.

- "This app runs the change on 300 awkward order lists, finds the smallest one that breaks an agreed rule, and shows what makes it break." | web/app/Desk.tsx:25 | Pressed the check on attempts 1 to 3 in Chromium; `web/tests/search.test.ts` checks the smallest cases. "Smallest" means that no single simplification the search knows still breaks the rule.
- "The agent's own tests read 5 of 5 pass." | php/tests/HarnessTest.php:80 | phpunit, and read on the page
- "The verdict is Do not merge: the buyer pages to the end and never sees order 1." | web/tests/search.test.ts:13 | vitest, and read on the page
- "One second between them, and it passes." | web/tests/search.test.ts:23 | vitest, and read on the page
- "Its tests read 6 of 6 pass, and the lost order is back, but page 2 shows an order of another company." | web/tests/rules.test.ts:47 | vitest and phpunit, and read on the page
- "The same code is now wrong by one cent, because the agreement changed." | web/tests/search.test.ts:43 | By hand: 26.42 + 68.04 = 94.46, less 10% is 85.014, so 85.01 rounded once. By line 23.78 + 61.24 = 85.02. The page shows both numbers.
- "Seven awkward situations, counted in both" | web/lib/situations.ts:5 | `web/tests/search.test.ts` checks the counts for attempt 2 by hand
- "Paste order lines or choose a CSV file, up to 200 orders" | web/lib/csv.ts:5 | 200 orders tried in Chromium, in jobs of under a second each
- "Ten versions of the file, eight with a planted fault" | web/lib/planted.ts:8 | vitest runs each version; pressed Test the checker, ten rows read "right"
- "The rules see only the answers and the SQL." | web/lib/rules.ts:32 | `judge` is given the orders, the trace and the settings, not the file
- "It explains the fault and repairs nothing." | web/lib/explain.ts:46 | Pressed Ask a model to repair it with `LLM_GATEWAY_URL` unset, malformed, dead, and with the server stopped
- "It must clear two correct versions, written differently, and catch eight wrong ones." | web/tests/search.test.ts:53 | vitest, and the exam on the page
- "A job longer than 10 seconds is stopped." | web/lib/browser-engine.ts:8 | Pasted a change with `while (true) {}`: stopped after 10 seconds, and the next check ran
- "The first visit loads about 6 MB." | web/scripts/pack.mjs:14 | 6.5 MB of packed engine and script files in the built image, 2026-12-24
- "Calls stop at 10 an hour for each visitor and LLM_DAY_CAP a day." | src/changedesk/main.py:16 | pytest: limits count by visitor and by day. The visitor is the address the proxy passes on, so the day limit is the firm one.
- "Each check makes 300 order lists from a fixed seed, so a result can be repeated." | web/tests/generate.test.ts:7 | vitest, and four checks in a row in one Chromium tab with equal counts
