# Claims

- "Can we build 500 of these boards?" | src/catalog.ts:99 | the page default is 500 boards (web/main.tsx)
- "A sample list is already checked: 180 of 500 boards can be built and three parts are short." | src/catalog.ts:99 | npm test case "sample build is short three parts"; live page
- "The count reaches 500 of 500 and three events appear under Approval events." | src/service.ts:56 | live page: approved three, 500 of 500, three events listed
- "Up to five parts are offered, and a letter is read from the start of the reply." | src/model.ts:28 | npm test model cases; live page suggested AM-USBC16-SMT
- "The model picks from a short list built by code." | src/model.ts:29 | npm test case "rejected by code"
- "A suggestion waits for a click." | web/main.tsx:159 | live page: Confirm needed before J1 counted
- "A near-miss part number is left open." | src/match.ts:92 | node script: NF-C0402-104K1 left open; NF-C0402-105K1 got only a shortlist
- "Substitutes are decided by rules." | src/plan.ts:14 | live Try anyway refused; node script: a 300mA part was allowed for a 500mA one, and 64KB for 128KB
- "Shared stock is drawn down once." | src/plan.ts:57 | npm test case "two lines using one part share its stock"
- "21 labelled lines, including ones that must not be matched" | src/eval.ts:5 | npm run eval: 4+3+3+5+6 cases

## Not run

- The container image was not built. Local runs used PostgreSQL 16 with no model.

## Pictures

pending

## Unsure

- none
