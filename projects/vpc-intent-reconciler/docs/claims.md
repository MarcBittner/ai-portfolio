# Claims

- "The model writes one line." | internal/core/change.go:16 | live: four chips each returned one line; go test ./... passed
- "Code gives the verdict." | internal/core/change.go:104 | live: OPEN_ADMIN_PORT, PEER_UNAPPROVED and PREFIX_NOT_OWNED shown
- "A wrong verb is set aside." | cmd/vpcd/main.go:246 | read checkModelLine; go test ./... passed
- "The explanation is narration." | cmd/vpcd/web/index.html:1 | live: explain showed the narration label
- "The sample shows seven actions, including a hand-added rule to delete and one blocked peering between two companies." | internal/core/seed.go:20 | live: seven actions, one blocked
- "Six are applied, the blocked one remains, and a table shows which networks can reach each other." | internal/core/plan.go:108 | live: 6 applied, 0 left, 1 blocked
- "**Limits:** a request value over 128 KB, or with more than 200 resources in a list, is refused." | cmd/vpcd/main.go:96 | read
- "**Deletes:** resources missing from the intent are removed, and the checks do not block a delete." | internal/core/plan.go:64 | read Diff

## Not run

- `go run ./cmd/vpcd`: the steps were walked on the live address; `go test ./...` and `go run ./cmd/vpcd eval` passed here.

## Pictures

pending

## Unsure

none
