# Claims

- "A loop moves the cloud toward the request." | controller.go:110 | go test ./...; walked on the live address
- "A step takes at most one action, so creating, replacing a dead node and resizing share one path." | controller.go:110 | read Reconcile
- "Most broken rules come back together." | spec.go:73 | live: 1 node and 0.0.0.0/0 gave two reasons; live POST with 0.0.0.0/1 and 128.0.0.0/1 was accepted
- "Promotion picks the standby with the highest transaction id." | controller.go:83 | live: Kill primary, Run next step
- "A retried create call can return the first database." | api.go:158 | go test ./...; read

## Not run

- All Try it steps were walked on the live address.

## Pictures

- pending

## Unsure

- none
