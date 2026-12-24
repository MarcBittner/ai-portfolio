# Claims in the README of close-week-unblock-desk

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 6,020.39 | src/importTrial.ts, the 12 amounts in cents add up to 602039
- fourth | src/plan.ts rank() over src/data.ts, and the live page: the blocker with 31 hours is row 4

## Sentences

- "Sends one batch twice at once to a real database, with no guard, with a lookup first, and with a unique key" | web/App.tsx:140 | read the three buttons and src/importTrial.ts
- "The score is firms affected, times one plus the days of work queued behind, divided by the hours it takes the manager." | src/plan.ts:11 | read; worked out for all five blockers, the one waiting 31 hours is still fourth
- "no guard and a lookup first each save 12 duplicates, the unique key saves none" | tests/desk.test.ts:59 | read the test, which checks all three ways

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Node 22 and PostgreSQL 15.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows the desk after step 5. `after.webp` shows the retry test after all three buttons. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
