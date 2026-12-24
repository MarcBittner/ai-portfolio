# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "The server decides who sees what." | src/store.ts:149 | `npm test`, 9 tests passed; compared the list of the finance lead with that of the analyst
- "A department lead gets the requests of that department, without the reason text, and other requests are left out of the answer." | src/permissions.ts:13 | `npm test`, 9 tests passed; read the answer sent to the finance lead
- "There is no real sign-in: a visitor picks a person from a menu, so this shows the rules and does not protect data." | src/server.ts:43 | called the API as different people without a password
- "A high risk request needs two approvals." | src/store.ts:114 | `npm test`, 9 tests passed; approved the example as analyst, then as CISO
- "Restricted data, more than 30 days, or a serious incident makes it high risk." | src/flow.ts:34 | submitted the example; read the rule
- "If the analyst is late and has not answered after a reminder, the request is escalated, and then the CISO alone can approve it." | src/permissions.ts:28 | moved the clock twice and approved a high risk request as CISO: approved in one step
- "An approver cannot decide on their own request." | src/permissions.ts:25 | `npm test`, 9 tests passed; submitted as the analyst: no buttons were offered
- "The server refuses it, whatever the page shows." | src/store.ts:110 | `npm test`, 9 tests passed
- "It compares the chosen person, so without real sign-in a visitor can switch and approve." | src/permissions.ts:25 | switched person on the page and approved
- "Sensitive reasons stay inside." | src/flow.ts:46 | `npm test`, 9 tests passed; read the payload table under Flow runs
- "The ticketing system gets the reason text only when the data is marked internal." | src/flow.ts:46 | `npm test`, 9 tests passed
- "The type of request and the system name are still sent." | src/flow.ts:42 | read the payload of a restricted request
- "A failed step is shown and can be run again." | src/store.ts:81 | `npm test`, 9 tests passed; failed and resubmitted a run
- "The ticket is tied to the request, so a rerun does not make a second one." | src/store.ts:83 | `npm test`, 9 tests passed
- "The demo fails before the ticket is made. It does not try a ticket that was made but whose reply was lost." | src/store.ts:77 | read the code: a failed run creates no ticket
- "Tests: 9 tests cover the approval steps, escalation, roles, the reason text, reruns and refused calls." | tests/app.test.ts:24 | `npm test`, 9 tests passed
- "The page opens on port 8080." | src/server.ts:85 | `npm start` with `PORT` set for the test run

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
