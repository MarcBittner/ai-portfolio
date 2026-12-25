# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "The page opens on **Granite Mutual**, with four records on hold and five sales that cannot be paid." | internal/onboard/sample.go:62 | live: 4 records on hold, 5 sales
- "The fix is already previewed: three records released, and the commissions that change are listed." | internal/onboard/onboard.go:244 | live: 3 held records released
- "A model's column choice has to fit the values." | internal/onboard/draft.go:54 | go test ./internal/onboard ok; live Cedar draft
- "Known codes are not left to the model." | internal/onboard/draft.go:150 | code read; live Cedar codes all marked rules
- "A publish is checked on the server." | internal/server/server.go:118 | live Try a wrong mapping blocked; go test ./internal/server ok
- "The preview shows the money." | cmd/onboard/web/index.html:164 | live: change table with commission rows
- "The raw rows are kept." | internal/onboard/onboard.go:147 | live Publish and replay, then Rebuild from the log matched
- "A first mapping must read at least 3 in 4 rows cleanly." | internal/onboard/onboard.go:309 | go run ./cmd/onboard eval
- "logs are in memory, up to 500 visitors, and are lost on restart" | internal/server/server.go:15 | code read

## Not run

- The Dockerfile image build.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
