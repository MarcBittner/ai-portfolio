# Claims

- "It is waiting on the provider and its history shows the timeout." | api.go:408 | live demo
- "Lists recent orders with their status, those waiting on someone first" | api.go:110 | live demo list
- "One key, one payment." | service.go:183 | go test ./... (retries at once); live burst showed 0 charged twice
- "A timeout is not a failure." | service.go:240 | live demo: ORD-1042 stayed waiting until asked
- "The ledger moves with the status." | service.go:270 | live history showed status change and ledger posting
- "A slow fraud vendor gets a limit." | service.go:30 | go test ./...
- "If it has not answered in 150 ms, a payment up to PKR 5,000 goes on." | service.go:30 | live demo ORD-1043 held for review; go test ./...
- "The demo stops taking new payments at about 3,000." | api.go:27 | read the code

- "A status request sent while the fraud check is still running marks the payment failed." | service.go:239 | second reader: status at about 60 ms on a slow fraud check

- "A card payment of PKR 5,000 or less is then charged anyway." | service.go:197 | second reader: charged at 500000 paisa, held at 500001

## Not run
- `git clone`: the commands after it were run from a sparse checkout, with the database and Redis on other ports. `go run .` was run the same way.

## Pictures
pending

## Unsure
none
