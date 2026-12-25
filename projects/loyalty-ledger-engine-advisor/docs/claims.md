# Claims: loyalty-ledger-engine-advisor

- "Code finds the faults; the model only explains them." | internal/advisor/findings.go:69 | go run ./cmd/ledgerd eval: gate PASS. Live: five findings with no model call.
- "A model answer with an new digits is thrown away." | internal/advisor/narrate.go:25 | eval narration checker 6 of 6. Live: the duplicate answer used only fact numbers and was shown.
- "Applying needs an approval on record." | internal/advisor/advisor.go:208 | Live: Apply before Approve gave "Refused: approval required before apply."
- "Big changes are blocked." | internal/advisor/findings.go:54 | Live: the tier finding showed BLOCKED and Approve was disabled; go test ./... passed.
- "A change that touches more than 10 members or moves more than 5,000 points cannot be approved or applied." | internal/advisor/findings.go:54 | eval: blocked change cannot be approved true. Read both checks in advisor.go.
- "A fix is a new entry, and history is not rewritten." | internal/ledger/store.go:46 | Live: applying the duplicate took the log from 4363 to 4364 entries.
- "Data: 140 generated members from a fixed random seed plus nine hand-built ones." | internal/ledger/seed.go:22 | Read the seed; live page showed 149 members.
- "Four of the nine have a fault; five look like faults and are not." | internal/ledger/seed.go:22 | Read the seed; eval: decoys flagged 0 of 5.
- "Storage figures: arithmetic for 5,000,000 members, 48 events a year, over five years, using constants in the code and this ledger's average entry size." | internal/advisor/capacity.go:21 | Live Storage tab showed the same inputs.

## Not run
- Approving and applying both split sets was not done on the live address; the eval does it (closure true).

## Pictures
Pending.

## Unsure
Nothing.
