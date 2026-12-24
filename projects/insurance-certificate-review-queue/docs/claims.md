# Claims

Runs were made on a local copy with the commands under Run it, against MongoDB 7 in Docker. A Chromium browser did the page steps, `curl` the rest.

- "**The checks are fixed rules.**" | src/rules.ts:45, src/rules.ts:89 | The first certificate failed on the holder's name (missing "LLC") and on the limit; the correction request held the same two points.
- "**An exception needs a written reason.**" | src/review.ts:31, src/review.ts:40 | **Approve** with an empty box: "2 checks fail. Write the reason for the exception (10 characters or more)." Attempt to break it: "aaaaaaaaaa" was accepted and stored, which is the stated limit.
- "**Two reviewers do not overwrite each other.**" | src/review.ts:44, src/review.ts:51 | Ten approvals of one certificate at the same time: one saved, the others told that someone else already decided. A wrong version was refused too.
- "**Loading time follows the queue, not the archive.**" | src/store.ts:27, src/speed.ts:15, src/schema.ts:91 | **Measure**: 6,048 documents read without the index, 23 with it for 23 rows, and 1 vendor query instead of 23.
- "The table compares how many documents the database reads with and without its index: about 6,000 against the few that are waiting." | src/speed.ts:23 | Page run: 6,048 against 23.
- "**Data:** 6,000 past certificates and 48 waiting ones, from a fixed seed, with dates set around today." | src/data.ts:71 | 3,000 past and 24 waiting for each of two customers; the measurement read 6,048 documents.
- "**Tests:** 13 tests cover the rules at their edges, both customers, exception reasons, two reviewers at once, the index and the request limit." | test/rules.test.ts:20, test/api.test.ts:31 | `npm test`: 13 tests, 13 pass.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.
- The project's own Docker image was not built.

## Pictures

Pending: `main.webp` and `after.webp`. The old `docs/screenshot.png` is no longer linked.

## Unsure

None.
