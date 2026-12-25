# Claims

- "With Release on v2.4.0 and Acting as on release engineer, press Promote to prod." | internal/promo/rules.go:98 | live demo: refused, not verified in staging
- "Small steps from observed state." | internal/promo/rules.go:143 | go test ./... with a local database; live rollout
- "It reads that state from the database at each step." | internal/promo/controller.go:63 | read the code
- "Going forward, at most two clusters of a wave are given the new version at a time; **Roll back** reverts them together." | internal/promo/rules.go:25 | read the code; go test ./...
- "After one fails its health check, no further cluster is given the new version." | internal/promo/rules.go:151 | live demo: prod-euw1-b stayed on v2.3.0
- "The server enforces the gates." | internal/promo/rules.go:70 | live demo refused skip and self-approval
- "The record is chained." | internal/promo/audit.go:26 | go test ./...; page showed chain verified
- "Health is a scripted rule: v2.4.0 fails in EU regions." | internal/promo/rules.go:193 | live demo

## Not run
- `git clone` and `createdb promo` as written: a local database with another address was used.

## Pictures
pending

## Unsure
none
