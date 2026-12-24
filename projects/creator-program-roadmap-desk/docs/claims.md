# Claims and how they were checked

For the reviewer. Lines refer to this project. "Local build" means the production build, started with the commands in the README and driven in Chromium or with direct requests.

## Claims

- "Loud requests go to the bottom." | src/desk.ts:44 | Read the ranking for each view in the local build; the agencies view has one asker and changes the verdict.
- "Going against the evidence takes a written reason." | src/desk.ts:126 | Requests to the local build: 15 spaces refused, 15 times the letter "a" accepted, shipping a loud request without a reason refused.
- "The cycle has a hard limit." | src/desk.ts:131 | Shipped 8 weeks of work, then a 6 week request was refused with 4 weeks left; filled to 12 and further requests were refused.
- "An account counts once per request." | src/desk.ts:146 | Logged the same account twice; the asked count rose by one. Also covered in tests/desk.test.ts.
- "Data: 22 accounts and 7 requests, built at each start and lost on restart." | src/seed.ts:1 | Counted the seed lists: 22 accounts and 7 problems in the local build.
- "If at least 3 accounts ask and under 40% of them work around the gap, the request sorts below the others, whatever its score." | src/desk.ts:44 | The code says 0.4. In the local build the two loud requests are the last two rows.
- "Ten calls from one customer add ten quotes and one asker." | src/desk.ts:146 | INSERT OR IGNORE on the pair of account and request; two calls from one account were tried and gave one asker.
- "It scores each request by the hours customers lose and the revenue at risk, against the effort to build it, and drafts the reply to those who asked." | src/desk.ts:54 | Read the formula, then the table in the local build: the top row has 14 hours, $55,200 at risk and 2 weeks (34.6). The request with 39 hours is fourth (8.9).
- "Spaces at the start and end are left out of the count, spaces in the middle are not." | src/desk.ts:125 | Said no with 15 spaces, and with 14 letters padded with spaces: both refused. The letter a, 13 spaces and the letter b: accepted.

## Not run

- The Try it steps on the live address: the network of this session refuses that host. The same steps were done on the local build.
- Whether the badge links and the live address answer: refused for the same reason, so the check ran with `--no-net`.

## Pictures

- `docs/main.webp`: pending. Should show: Ranked asks with verdicts beside the plan for this cycle.
- `docs/after.webp`: pending. Should show: A refused decision with the reason field and the quotes behind the request.

## Unsure

- Nothing left in the README that could not be traced to the code or a run.
