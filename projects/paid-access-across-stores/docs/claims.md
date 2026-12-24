# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "One function decides access." | src/shared/entitlement.ts:80 | Followed the callers: src/server/app.ts and src/shared/release.ts both call it, and the profile gets its result. Compared before and after for each listed customer.
- "Repeats and late messages do not change the answer." | src/shared/entitlement.ts:62 | Delivered twice and in reverse in the local build: the shared answer stayed the same.
- "A rule change is tried on the customers first." | src/shared/release.ts:18 | Ran 0, 3, 16 and 30 days and cleared both boxes in the local build. Read that equal plans are skipped without comparing end dates (line 25).
- "The release is held: 7 of 65 customers would lose access they paid for." | src/shared/release.ts:30 | Read the verdict in the local build.
- "Data: 5 customers you can open and 60 generated ones that only the release check uses." | src/server/app.ts:58 | The list request returns the first five; the release check reports 65 checked.
- "A refund ends the access that purchase gave, also for paid time that is left." | src/shared/entitlement.ts:89 | C-103 in the local build. Called the function with one plan refunded, and with two plans both refunded: free each time. Then with a failed payment dated after a refund: it answered with the paid plan, which is the gap stated.
- "A customer with a second valid plan keeps access through that one." | src/shared/entitlement.ts:111 | Called the function with two plans, one refunded: the answer was the paid plan, from the other store.
- "Some rules have no test, for example that a canceled plan runs to the end of the paid period, or that a removed team seat ends access." | tests/entitlement.test.ts:25 | In a copy, ended canceled plans at once, then in another run let removed team seats keep access: all 9 tests passed both times. Ignoring refunds, the retry days or the bundle rule made a test fail.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: One customer with the old answers beside the shared one.
- `docs/after.webp`: pending. Should show: A held release with the customers who would lose access.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
