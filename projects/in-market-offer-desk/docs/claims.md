# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "Some shoppers get no offer on purpose." | src/domain.ts:124 | Launched campaigns with 0, 10, 25 and 50% held back: groups under ten got the "too small" text.
- "The budget goes to the strongest intent first." | src/domain.ts:44 | Budget 100 in the local build: 10 offers, $92 expected, 48 past the budget.
- "A repeated order counts once." | src/store.ts:113 | Sent one order again with the same delivery id and with a new one: both ignored. A wrong signature got 401.
- "A campaign code counts only for a shopper who got the offer." | src/store.ts:120 | Signed an order with the code for a held back shopper: stored with no campaign, and counted in that group.
- "Who this reaches shows 47 shoppers who get the offer and 14 held back, with a sample message per channel." | src/domain.ts:38 | Read after a reset in the local build.
- "Now 10 shoppers get the offer and 48 are past the budget." | src/domain.ts:57 | Did the step in the local build.
- "Campaign results compares both groups: about $763 in added sales for $211 in discounts." | src/domain.ts:126 | Did the step after a reset in the local build: 9 of 47 bought against 1 of 14.
- "A value such as 12.5 previews but fails at launch." | src/schema.sql:25 | Sent 12.5 to the local build: the preview answered 200, the launch 400 with a database message about integers.
- "Without one, a random key is made at start, and the app signs its own orders with it: **Send a test order**, **Send the same order again** and **Simulate one week of orders**." | src/main.ts:9 | Started the local build with no key and used the requests behind the three buttons: orders accepted, the repeat ignored. Orders signed outside the app with an empty and with a guessed key both got 401.
- "An empty value counts as a key, and then anyone can sign." | src/main.ts:9 | Started the local build with the key set to nothing: an order signed outside the app with an empty key was stored.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.
- The Dockerfile, which starts its own PostgreSQL. The app and its tests ran on a local PostgreSQL 16 instead.

## Pictures

- `docs/main.webp`: pending. Should show: The campaign builder with audience, cost and sample messages.
- `docs/after.webp`: pending. Should show: Campaign results with both groups side by side.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
