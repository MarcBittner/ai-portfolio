# Claims in the README and what backs them

- "It tries every order of the open fixes and every owner who knows the area." | src/shared/planner.ts:104 | tests/planner.test.ts, and an independent brute force over 2,044 random weeks (up to three people, no pairing): same weddings and guests in each
- "Postgres runs the change queue through the worker's SQL once for each of the 32 combinations of fixes." | src/server/evidence.ts:62 | tests/replay.test.ts replays each fault under single fixes and sets of them
- "The board says 7 weddings can move today, 11 more by next Monday, and 6 wait." | tests/api.test.ts:39 | the sample test: 7 today, 18 in the week, 24 in all; counted by hand on the board
- "The guest list is repaired, but the headcount is now 77 instead of 79." | tests/api.test.ts:48 | the replay of this wedding; by hand: skipping the late change also skips its 2 seats
- "Now 15 more weddings can move, not 11." | tests/api.test.ts:43 | the sample test with one more Firebase day: 22 in the week, 7 of them today
- "It locks the board and tests each wedding once more." | src/server/store.ts:129 | two moves at the same moment: one 200, one 409
- "If both sides changed the same party, it refuses until a person chooses." | src/server/store.ts:192 | tests/api.test.ts: refused with 409 until a choice is sent
- "Own export: up to 60 weddings, 3,000 parties and 3,000 events." | src/server/intake.ts:14 | an export of 60 weddings, 3,000 parties and 3,000 events in the container at 256 MB and half a CPU: answered in 8 seconds
