# Claims

- "Changed line totals are split by cause." | src/FundAllocation.Api/Parity.cs:36 | dotnet test: Causes_add_up_to_the_whole_difference passed; live Old vs new table read
- "The code turns on one behaviour at a time, in a fixed order, so the parts add up to the whole difference." | src/FundAllocation.Api/Parity.cs:38 | same test, 8 tests passed
- "Posting waits for decisions." | src/FundAllocation.Api/Desk.cs:63 | local app: POST /api/calls/q2/post before decisions answered "not cleared yet"
- "The server refuses to post until the three causes each have a written reason and the calls reconcile." | src/FundAllocation.Api/Desk.cs:54 | local app: a padded one-letter reason was refused; Keep desktop on excused left Q2 3,648,648.65 short
- "Leftover cents are placed by rule." | src/FundAllocation.Api/Engine.cs:44 | dotnet test: Largest_remainder_shares_add_up_to_the_total and Every_service_run_reconciles_to_the_cent passed
- "A posted run can be replayed." | src/FundAllocation.Api/Desk.cs:70 | live: posted Q2, corrected Okafor to 20000000, Replay matched to the cent, 7 lines differ today
- "The database refuses updates and deletes of posted runs." | src/FundAllocation.Api/Store.cs:28 | live: Try to overwrite answered "posted runs are append only"
- "Triggers do this." | src/FundAllocation.Api/Store.cs:30 | live update refused; delete trigger read in code only
- "seven investors and three calls" | src/FundAllocation.Api/Sample.cs:10 | counted in Sample.cs
- "The blocker list says the Q2 2026 call does not reconcile: 3,648,648.65 short." | src/FundAllocation.Api/Parity.cs:62 | local app, Keep desktop behaviour on Excused investors: blocker read "3,648,648.65 short"

## Not run

- `docker build`: images are not built on this machine.
- Node 22: the web build and test ran on the machine's own Node.

## Pictures

pending

## Unsure

none
