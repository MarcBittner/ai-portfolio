# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "The model writes one paragraph." | src/brief.ts:59 | Read that the model is called from the brief route only; the rest of the page worked with no gateway set.
- "A figure outside the facts is thrown out." | src/brief.ts:21 | Stub gateway: "save 40%" was refused; "save forty percent" and a wrong use of 75% were accepted.
- "Common promises are blocked." | src/brief.ts:27 | Stub gateway: "we promise a fix" and a draft without the name were refused; "has our word" was accepted.
- "It works without a model." | src/brief.ts:69 | No gateway set in the local build: the standard opening appeared with "Model unavailable".
- "Yearly spend that is blocked falls from $5.58M to $3.66M, and moving the workload to production becomes a next action." | src/rules.ts:70 | Did the step in the local build and read the tile and the action list.
- "Under Structure the commit, set Average yearly commit ($) to 5,000,000." | src/app.ts:10 | Did the step in the local build; the server accepts up to 100,000,000.
- "The figure becomes 1,050,000 and the deal fits the forecast." | src/rules.ts:114 | Did the step after clearing the blocker in the local build.
- "Commit: the suggestion is 90% of the average yearly forecast, rounded down to $50,000." | src/rules.ts:117 | 0.9 and 50_000 in the code. The suggestion fitted for each of the five accounts at the stated terms; at 30% discount two of them did not fit.
- "When a gateway is set, it receives the account facts and the visitor's IP address, if the proxy in front of the app passes one on in the header it reads." | src/app.ts:42 | Stub gateway: a request with the header passed its value on as it was, also with two addresses in it. An address in the more common `x-forwarded-for` header was not used.
- "Without that header, as in a local run, the word "local" is sent instead." | src/app.ts:42 | Stub gateway: no header gave "local". An empty header gave an empty value.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: The portfolio scorecard above one account plan.
- `docs/after.webp`: pending. Should show: The drafted opening with its source and the check result.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
