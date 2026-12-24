# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "The model writes one thing." | src/question.ts:35 | The model is called only for the question route. Ran the desk with no gateway set: calls, roadmap, people and forecast all worked.
- "A reply in the wrong form is thrown out." | src/question.ts:15 | Stub gateway: "The bonus worked.", "Why did 3 people leave?" and "Why? And how?" were rejected; "Did two thirds of the wallets leave?" was accepted, which is the limit stated.
- "A good lift does not save a farmed reward." | src/desk.ts:60 | Read the card in the local build; the farming test runs before the ship test at line 64.
- "A stopped reward stays out of the plan." | src/desk.ts:139 | Sent a plan with ten requests pinned: both stopped items stayed "Stopped by experiment" and used weeks stayed within capacity.
- "It works without a model." | src/question.ts:49 | No gateway set, and a stub gateway answering HTTP 500: both showed the prewritten question with "Model unavailable".
- "The call changes from "Keep running" to "Ship", and expected retention rises from 20.4% to 21.8%." | src/desk.ts:163 | Did the step in the local build and read both figures.
- "The streak bonus raised retention from 18.0% to 21.8%, and the call is still "Stop", because suspected farming rose from 1.0% to 6.2% of wallets." | src/desk.ts:66 | Read from the experiment card in the local build.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: The desk with reward experiments, expected results and the quarter roadmap.
- `docs/after.webp`: pending. Should show: The streak bonus stopped for farming, with a research question below it.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
