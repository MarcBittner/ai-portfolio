# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "A changed response is caught before it is drawn." | src/core/contract.ts:12 | Local build with "Renamed a field": the reader listed the missing fields and drew nothing. Read the check: text, number and list only.
- "The link carries what that app version understands." | src/core/handoff.ts:36 | Tried iOS 4.1, Android 4.2 in Spanish, Android 4.0 and no app in the local build.
- "A newer place on the phone is kept." | src/core/handoff.ts:53 | Phone saved at page 2: page 4 opens with the box clear, page 2 with it ticked.
- "Both platforms must pass on their own." | src/core/release.ts:29 | Set 60, 80 and 95 in the local build: 3, 2 and 0 of 4 features were ready.
- "The phone card follows to page 4." | src/core/handoff.ts:48 | The reader starts at page 3 of 5; after one press both cards say page 4.
- "The phone keeps page 2 and offers page 4." | src/core/handoff.ts:55 | Did the step in the local build.
- "Faults: the slow mode waits 2.5 seconds, and the down mode answers 503." | server/app.mjs:19 | 2500 ms in the code; tried both modes in the local build.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: The web reader beside the phone handoff card.
- `docs/after.webp`: pending. Should show: The reader listing the fields that changed in the partner response.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
