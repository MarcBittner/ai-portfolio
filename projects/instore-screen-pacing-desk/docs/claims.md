# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm run build`, `npm test` (10 passed), `npm start`. Also a throwaway script that played 1,500 random days on the built engine (9,892 bookings, screens going off and on, partial proofs).

- "It says 900 of 1890 wanted plays are available." | src/engine.ts:81 | pressed Check avails after a reset in the local app and read the line
- "Sunfield Juice shows 192 plays under **Released** and 192 under **Make-good**." | src/engine.ts:147 | did step 3 in the local app and read the row
- "The screen stayed off, so Sunfield Juice ends with 192 plays under **Owed**." | src/engine.ts:195 | did step 4 in the local app and read the row
- "**Booking cannot oversell a screen.**" | src/engine.ts:86 | 1,500 random days, used seconds compared with capacity after each action: 0 over; test "avails reports sold-out inventory and booking never oversells" passes
- "**A play without proof does not count as run.**" | src/engine.ts:153 | took a screen offline and played on: its 192 plays moved to Released, Confirmed did not include them
- "**Missed plays move close by.**" | src/engine.ts:166 | step 3 note names two other screens in the same store; random days: 0 cases of two brands of one exclusive category on a screen and daypart
- "This needs free time on one of those screens in a later daypart of the campaign." | src/engine.ts:179 | after the morning, with free screens: 10 missed plays moved to midday; with each screen fully sold: 0 moved, 10 owed with two dayparts left; a campaign booked for the morning only: 10 owed
- "Plays that do not fit are owed." | src/engine.ts:195 | same runs, read the Owed column; after the evening: "192 still owed"
- "**A proof sent twice counts once.**" | src/engine.ts:131 | posted one event id twice: 201 accepted, then 200 duplicate; a new event id with the same plays: accepted, which is the stated limit
- "A proof that arrives after its daypart closed is refused too, because those plays were already moved." | src/engine.ts:140 | posted a morning proof after the morning closed: 409, "exceeds the 0 still open"

## Not run

- Live address: this session's network refuses it. All Try it steps were done in a browser on the local build.

## Pictures

Pending. `docs/main.webp`: after Try it step 2, before booking. `docs/after.webp`: after step 4.

## Unsure

Nothing.
