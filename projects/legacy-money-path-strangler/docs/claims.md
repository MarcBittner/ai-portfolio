# Claims

- "Code decides and the model only words the note." | internal/server/server.go:161 | read reviewAnswer and planAnswer; verdict comes from review.Check
- "A model note is screened for made-up numbers and ids." | internal/llm/llm.go:48 | go test ./... and eval: guard rejected 3/3
- "A model note must name the key items." | internal/server/server.go:93 | walked sample A on the live address: "model reply rejected: it does not name discard"
- "The new service charges once per idempotency key." | internal/modern/modern.go:50 | POST /api/pay mode modern on the live address: one charge
- "The counts show 13 requests replayed and 3 extra card charges by the old code." | internal/replay/replay.go:53 | live page text
- "Sends one payment up to 5 times and shows the card charges" | internal/replay/router.go:33 | POST /api/pay sends 9 gave 5 charges
- "An unused idempotency key parameter satisfies the second rule." | internal/review/review.go:97 | POST /api/review with func Pay(c *P, idemKey string, cost float64) and no check: verdict review

- "A review request over 16 KB is not read yet comes back as \"review\", which is no approval." | internal/server/server.go:185 | 17 KB request with a float charge on the live address: verdict review

## Not run

- None of the Try it steps was left out; all were walked on the live address.

## Pictures

- pending

## Unsure

- none
