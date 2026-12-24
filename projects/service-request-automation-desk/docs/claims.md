# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium.

- "A retry does not open a second account. Each call carries a key made of the request number and the step, and the service returns the saved account for a key it knows. The limit: a second request for the same person has a new number, so it opens another account." | src/app.js:52 | local: 504, then 200 with the same ACC-1, one account. Broken on purpose: four requests for RN-1042 opened four accounts, the stated limit
- "Failures that can pass are retried. No answer, a rate limit or a server error gets up to three tries. The limit: the waits are a quarter and half a second, so a longer outage needs a person to press replay." | servicenow/AccessRequestPolicy.js:22 | local: Fails twice closed without help on the third try, Down stopped after three 503. Read: waits are 250 ms times the attempt
- "Approvals come before the first call, in order. The supervisor goes first. Patient data or an administrator role adds the security officer. The limit: approving is a button, and there is no sign-in behind it." | src/app.js:179 | local: security officer first gave 409, a second approve gave 409, and no call was listed before both approvals
- "The ranking weighs more than hours. It uses hours, reopened tickets, staff votes, how much can be automated and the days to build. The limit: votes can outweigh the rest. With 50 extra votes, the second type moved to first." | servicenow/AutomationBacklog.js:11 | local: 50 votes put Remove access when staff leave at 22.7, above 21.5
- "The rules live in platform-style script files. The app and the tests load the files in `servicenow/` as they are. The limit: they have not been run on the real platform." | src/scripts.js:10 | read: both files are read from servicenow/ and run in a vm context that adds only Class
- "System access for new or moved staff ranks first with a score of 21.5." | servicenow/AutomationBacklog.js:14 | local: read in the table
- "Press Vote beside Remove access when staff leave, and its score goes from 8.8 to 9.1." | servicenow/AutomationBacklog.js:14 | local: read before and after one vote
- "Four behaviours: healthy, saves but the reply times out, fails twice, and down." | src/app.js:10 | local: Down, Fails twice and the lost reply were run
- "Minutes avoided: each closed request counts as 25 minutes, the sample figure for this ticket type." | src/app.js:36 | local: 25 after one closed request, 50 after two
- "`node:test`, 6 tests" | test/app.test.js:27 | npm test: tests 6, pass 6

## Not run

- The live address. The steps were walked locally.
- The Dockerfile: no Docker daemon here.
- Node 18: the tests ran on Node 22.
- `.gitlab-ci.yml`: it is not used by this repository, so the README does not mention it.

## Pictures

- Pending: `docs/main.webp` and `docs/after.webp` are linked and are added later by a script.

## Unsure

- No sentence is left open.
