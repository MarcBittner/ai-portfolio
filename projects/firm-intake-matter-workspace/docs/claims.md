# Claims

- "A failed model call falls back to the rules." | src/app.ts:55 | npm test: 7 passed, including the refusal and bad reply cases
- "The model can change which names are checked." | src/rules.ts:41 | local run with a stub gateway: adverse became "Someone Else"
- "Matching compares whole names." | src/rules.ts:72 | read norm and conflictCheck
- "Approval is for partners." | src/app.ts:78 | live demo: paralegal got "only a partner can approve an engagement"; no reason got a refusal
- "Tested with Node 22.24; `package.json` asks for 22.13 or newer." | package.json:4 | npm test on Node 22.24.0 passed 7

## Not run

- the steps with a gateway of your own.

## Pictures

- pending

## Unsure

- none
