# Claims

- "Dev K. is first, after six low nights in a row." | internal/portal/domain.go:212 | live demo queue showed Dev K. first with 6 nights
- "A recommendation, a chart of up to seven nights, a form to log a night and a review request" | web/src/App.tsx:13 | live Patient screen
- "The recommendation is a fixed rule." | internal/portal/domain.go:66 | live demo: advice went from Tighten to Keep after logging a night
- "It averages sleep efficiency over up to the last seven nights, and waits for five." | internal/portal/domain.go:68 | read the code; go test -race ./...
- "A run of low nights goes to a person first." | internal/portal/domain.go:94 | read the code
- "The server checks each night." | internal/portal/domain.go:171 | live demo refused 500 asleep in 450 in bed
- "A low streak outranks a request." | internal/portal/domain.go:229 | live queue: Dev K. above Lena S.
- "anyone can open the clinician queue" | web/src/App.tsx:131 | live page, no sign-in

## Not run
- `git clone`: the commands after it were run from a sparse checkout, except `go run`, which the second reader runs.

## Pictures
pending

## Unsure
none
