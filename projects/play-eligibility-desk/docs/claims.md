# Claims in the README of play-eligibility-desk

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 25.00 | src/main/resources/static/index.html, the default stake of 25 shown with two decimals

## Sentences

- "While its decision is among the newest 200, the same key gives back the stored answer" | src/main/java/dev/playcheck/PlayService.java:26 | sent a $25 bet, 199 others, then the same request: stored answer, open stakes $25
- "After that, a repeat is checked as a new bet and can reserve again." | src/main/java/dev/playcheck/PlayService.java:73 | the same with 200 others: reserved again, open stakes $50

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with JDK 21, Gradle 8.10.2 and PostgreSQL 15.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows a $25 bet on the account close to its limit. `after.webp` shows step 4. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
