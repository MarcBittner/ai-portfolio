# Claims

- "A page needs a fast burn that is still going on." | src/Desk/Domain/BurnRate.cs:25 | dotnet test (spike test passes); POST /api/services/clock/page on a healthy service gave 204
- "The restored orders are checked before the swap." | src/Desk/Data/Store.cs:206 | dotnet test (ApiTests expects 409 on a swap with no restore); walked restore and swap
- "Review text is scrubbed before it is stored." | src/Desk/Domain/PhiScrubber.cs:15 | published a review on the live address: name and record number replaced, 2027-01-05 and 5551234567 kept
- "A task moves to SRE with a runbook, an alert and access." | src/Desk/Data/Store.cs:253 | walked payroll task: refused, then moved
- "Orders drop from 24 to 12 and the noon doses read 0 mg." | src/Desk/Data/Store.cs:179 | walked on live
- "The limit: this is a replay of 24 rows, not a database backup." | src/Desk/Data/Seed.cs:27 | 6 residents by 4 orders; live page showed 24

## Not run
- The Terraform file.

## Pictures
pending

## Unsure
