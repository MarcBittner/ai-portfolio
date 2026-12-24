# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "One function decides access." | src/shared/entitlement.ts:80 | Followed the callers: src/server/app.ts and src/shared/release.ts both call it, and the profile gets its result. Compared before and after for each listed customer.
- "Repeats and late messages do not change the answer." | src/shared/entitlement.ts:62 | Delivered twice and in reverse in the local build: the shared answer stayed the same.
- "A refund ends access, also for paid time that is left." | src/shared/entitlement.ts:71 | C-103 in the local build. Then called the function with a failed payment dated after a refund: it answered with the paid plan, which is the gap stated.
- "A rule change is tried on the customers first." | src/shared/release.ts:18 | Ran 0, 3, 16 and 30 days and cleared both boxes in the local build. Read that equal plans are skipped without comparing end dates (line 25).
- "The release is held: 7 of 65 customers would lose access they paid for." | src/shared/release.ts:30 | Read the verdict in the local build.
- "Data: 5 customers you can open and 60 generated ones that only the release check uses." | src/server/app.ts:58 | The list request returns the first five; the release check reports 65 checked.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: One customer with the old answers beside the shared one.
- `docs/after.webp`: pending. Should show: A held release with the customers who would lose access.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
