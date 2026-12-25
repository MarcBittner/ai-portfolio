# Claims checked for README.md

- "A retried create does not make a second cluster." | internal/cp/cp.go:101 | local run: Create pressed twice ("original cluster was returned"), then size large with the same key: HTTP 409.
- "A promotion to prod has to pass a gate." | internal/cp/promo.go:82 | local run: f-3 refused at 4.2%; f-2 promoted after two hours. A preprod rollback was applied without any check.
- "A repeated usage event is billed once." | internal/cp/billing.go:73 | local run: replay gave 6 duplicates, total unchanged; a hand-made event with quantity 1000000 was accepted.
- "Money is kept in whole micro-dollars." | internal/cp/billing.go:14 | `go test ./...` invoice amount test passed; read the integer arithmetic.
- "Clusters: three regions and three sizes of one, three or six nodes." | internal/cp/cp.go:18 | read the maps.
- "Names are 3 to 32 lowercase letters, digits or dashes." | internal/cp/cp.go:87 | read validName.
- "Billing: compute costs $0.40 per node-hour and storage $0.0002 per GB-hour, with 100 GB per node." | internal/cp/billing.go:14 | 400000 and 200 micro-dollars; the local invoice showed those rates.
- "It keeps up to 200 copies; one more drops the id that has held its place longest, and Reset demo does not renew that place." | cmd/server/main.go:37 | second reader: filled 200 sessions, reset the first, opened one more; the first was dropped

## Not run
- The Dockerfile was not built.
- No live address answers: https://cluster-control-plane-billing-desk.demo.tanglement.ai gave 404 "no such demo". All Try it steps were run on a local copy.

## Pictures
- pending: docs/main.webp and docs/after.webp

## Unsure
- none
