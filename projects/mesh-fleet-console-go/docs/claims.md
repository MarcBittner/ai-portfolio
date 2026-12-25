# Claims

- "One new peer appears, and the API log shows Idempotent-Replay: true for the second call." | cmd/server/main.go:108 | live: Add peer twice
- "The page works through the public API." | cmd/server/web/index.html:45 | read the script: its fetch calls go to /api/v1; walked on the live address
- "A blocked route says why." | internal/mesh/store.go:232 | go test ./... (TestRouteAndReroute)
- "The checklist comes from fixed rules." | internal/mesh/plan.go:50 | live: a billing request matched no rule and got the question
- "It reads 70 ms through lab-edge." | internal/mesh/store.go:65 | live: hq-gateway, lab-edge, branch-sf, 70 ms
- "The route now goes through warehouse-gw at 75 ms." | internal/mesh/store.go:65 | live: that route and figure
- "The server writes nothing to disk and keeps at most 200 networks." | cmd/server/main.go:20 | read

- "Sites follow the same rule up to 21." | internal/mesh/store.go:51 | read siteRe

## Not run

- All Try it steps were walked on the live address.

## Pictures

- pending

## Unsure

- none
