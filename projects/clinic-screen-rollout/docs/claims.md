# Claims in the README of clinic-screen-rollout

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 24 | Rollout.kt, the first clinic has 30 devices and 6 of them are on the lab bench
- 4 of 24 | live page after step 2

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with JDK 21, Gradle 8.10.2 and Node 22 for the page.
- `LLM_GATEWAY_URL` was not set in the local run. The model note was seen on the live address, where it passed the check twice.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows step 2 after the halt. `after.webp` shows steps 3 and 4. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
