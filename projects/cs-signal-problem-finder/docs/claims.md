# Claims

- "**The problem counts are computed from the account records.** Four rules pick accounts for hand-edited scores, heavy exporting, a changed main contact with falling logins, and unfinished playbooks." | src/analyze.ts:22 | ran the page; read the four predicates
- "It shows 13 accounts, $583k of yearly revenue (ARR) and 3 tickets filed." | src/analyze.ts:39 | live demo step 1
- "The result under step 3 says overrides went from 2 to 1.1 and `ship wider`." | src/analyze.ts:151 | live demo step 3
- "This one moves from 6 to 5.5 and says `kill`, meaning stop." | src/analyze.ts:154 | live demo step 4
- "The limit: the first two verdicts are always `push back`; only the third depends on how many accounts match." | src/analyze.ts:112 | read reviewRequest
- "**A trial can say stop.** A move of 40% or more says `ship wider`, 20% or more says `iterate`, and less says `kill`." | src/analyze.ts:166 | npm test and the four live trials
- "The limit: the trial decision does not read it, so the text saying the condition did not trigger is not a check." | src/analyze.ts:166 | read runPilot; killIf is not used
- "Nothing is sent to a real customer system." | src/server.ts:13 | read the routes; no outgoing calls
- "A generator with a fixed seed builds the accounts, so each start gives the same ones." | src/data.ts:35 | local and live pages showed the same text
- "A trial always takes the first three accounts in a problem's list." | src/analyze.ts:161 | live trials; read the slice

## Not run

- `docker build`: not printed and not run.

## Pictures

Pending: `main.webp` and `after.webp` are added later by a script.

## Unsure

Nothing.
