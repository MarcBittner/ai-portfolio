# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "A changed response is caught before it is drawn." | src/core/contract.ts:12 | Local build with "Renamed a field": the reader named three missing fields, counted the rest and drew nothing. Read the check: text, number and list only.
- "The link carries what that app version understands." | src/core/handoff.ts:36 | Tried iOS 4.1, Android 4.2 in Spanish, Android 4.0 and no app in the local build.
- "A newer place on the phone is kept." | src/core/handoff.ts:53 | Phone saved at page 2: page 4 opens with the box clear, page 2 with it ticked.
- "Both platforms must pass on their own." | src/core/release.ts:29 | Set 60, 80 and 95 in the local build: 3, 2 and 0 of 4 features were ready.
- "The phone card follows to page 4." | src/core/handoff.ts:48 | The reader starts at page 3 of 5; after one press both cards say page 4.
- "The phone keeps page 2 and offers page 4." | src/core/handoff.ts:55 | Did the step in the local build.
- "Faults: the slow mode waits 2.5 seconds, and the down mode answers 503." | server/app.mjs:19 | 2500 ms in the code; tried both modes in the local build.
- "The reader names the first 3 missing fields and counts the other 7." | src/Reader.tsx:69 | Did the step in the local build: three lines, then "and 7 more".
- "If some are wrong, it names the first three and counts the rest it found, instead of showing blank panels." | src/Reader.tsx:69 | Renamed one field in all panels: 3 named, 7 counted. Ran the check on an empty caption (one problem), on a chapter without its title and one page id (two problems), and on a caption of one space, which passes.
- "The handoff to Android 4.2, which ignores the language, and the slow and empty modes are not tested." | tests/core.test.ts:19 | Removed the two modes and the language note in a copy, then in another run made Android 4.2 unable to open a chapter: all 12 tests passed both times. Removing the down or the changed mode made a test fail.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: The web reader beside the phone handoff card.
- `docs/after.webp`: pending. Should show: The reader naming three changed fields of the partner response and counting the rest.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
