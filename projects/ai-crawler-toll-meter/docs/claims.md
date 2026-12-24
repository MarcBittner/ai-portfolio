# Claims

Format: `- "<sentence>" | file:line | what was run`. The app was run locally with no gateway.

- "A model proposes a use and a person approves." | internal/server/server.go:132 | classified and approved the sample bot with no gateway
- "A model's quote is checked for a paid use." | internal/toll/classify.go:75 | go test
- "Rules answer when the model does not." | internal/toll/classify.go:92 | ran with no gateway
- "A name alone is not trusted." | internal/toll/toll.go:66 | pressed Impostor using its name; curl with a browser user agent
- "A listed crawler must also come from its own address range." | internal/toll/toll.go:66 | curl with -A ExampleTrainBot/1.0
- "A retry of a paid page adds no record." | internal/toll/toll.go:127 | pressed retry; go test concurrent copies
- "8,000 reads plus retries give 8,000 records." | internal/toll/burst.go:24 | go run ./cmd/tollmeter eval
- "The second returns 403 for the wrong address." | internal/toll/toll.go:198 | ran both curl commands locally
- "Run directly, a caller can set that header and pose as a crawler." | internal/server/server.go:74 | curl with x-forwarded-for 192.0.2.9: HTTP 200, charged

- "Billable reads, the amount to invoice and retries charged nothing" | cmd/tollmeter/web/index.html:95 | pressed retry in the browser

## Not run

- The live demo: the address was refused by the network here.
- The git clone command.
- A real model gateway.

## Pictures

pending (docs/main.webp, docs/after.webp)

## Unsure

None.
