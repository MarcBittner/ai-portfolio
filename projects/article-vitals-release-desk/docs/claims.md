# Claims

Run on a local copy (Node 22, `npm run build` and `npm start`) with a scripted Chromium. The limits were tried by calling the functions in `lib/` with changed samples.

- "Article pages paint their main content after 4.00 seconds, against a budget of 2.50, and their layout jumps too much." | components/Desk.tsx:62, lib/traffic.ts:7 | Read the table: 4.00 s and 0.173 are marked over.
- "The 07:35 ad stack release added 1.93 seconds and is marked "Cause"." | lib/attribution.ts:27, lib/attribution.ts:29 | Pressed the button and read the row: +1.93 s and +0.123.
- "Article pages drop to 2.20 seconds, and the page reports 235 minutes to restore." | components/Desk.tsx:123, lib/traffic.ts:59 | Switched the flag off and read the table and the message.
- "A release is judged on the pages it touched." | lib/attribution.ts:27 | Added 1500 ms to all pages from 09:05: no new release blamed. Slowed only the home page from 10:50: the 10:40 release was blamed for it.
- "The latest release is not the default suspect." | lib/attribution.ts:19, lib/attribution.ts:20, tests/desk.test.ts:12 | The 10:40 release says "Not the cause".
- "Undoing the wrong release does not count as a fix." | components/Desk.tsx:124, components/Desk.tsx:28, tests/desk.test.ts:26 | Rolled back the 06:10 release: "That release was not the cause." The team table already counted the failed release.
- "AI-written code needs a named reader and a test." | lib/review.ts:35, lib/review.ts:36, tests/desk.test.ts:35 | Approve stayed disabled after the changes, and opened after picking a name.
- "The page has one fixed proposal, not a real pull request." | lib/review.ts:13 | Read from the code.
- "**Not included:** real reader data, real flags or rollbacks, alerts, and any AI model." | lib/traffic.ts:50 | Searched the code: no outgoing request and no model.

- "**Data:** one sample a minute for each page type, from 05:00 to 11:30." | lib/traffic.ts:26, lib/traffic.ts:27, lib/traffic.ts:53 | Minutes 300 to 690 of the day, read from the code.


## Not run

- The live address: this network refuses it, so the steps were done on a local copy.
- `docker build`: no Docker service here. The commands under Run it were run instead.

## Pictures

- `docs/main.webp` and `docs/after.webp` are linked and still to be made.

## Unsure

- The live address is a guess. No file in the repository names one for this project. It follows the pattern of the two projects added in the same commit. Check it before publishing.
- `package.json` names no licence. The badge follows the LICENSE file of the repository.
