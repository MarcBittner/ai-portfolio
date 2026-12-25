# Claims

- "Digits placed right after a dollar sign, with at most one space, have to match the paid sum, the deductible, their total or the expected recovery." | src/letter.ts:22 | checkDraft on an extra "$99,999": rejected; on "USD 99999": passes
- "The draft also has to state the demanded amount, contain the words 30 days and may not use the words sue, lawsuit, criminal or fraud." | src/letter.ts:31 | read the checks; live draft with a wrong figure was replaced by the template
- "The amounts paid, the fault share, the other policy limit, the limitation date and whether there is a third party set what is owed." | src/subro.ts:46 | npm test (arithmetic and cap cases)
- "No third party, a passed limitation date, or an insured at 51% fault or more returns a refusal from the server as well as a disabled button." | src/subro.ts:36 | POST /api/cases/C-1006/letter gave the 409 body; button disabled on the live page
- "Cases with no route to recovery get no draft." | src/app.ts:35 | same
- "On 1. Cases, the open claims are ranked by priority." | src/data.ts:20 | live page: 7 rows
- "the list narrows to three" | web/main.tsx:16 | live page: Texas or California gave 3 rows
- "It shows the evidence score, the limitation date and a warning that the date is 26 days away." | src/subro.ts:52 | live page C-1001

## Not run
- npm install, typecheck, test, build and start were run; the SAM template was not deployed.

## Pictures
pending

## Unsure
none
