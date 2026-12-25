# Claims

- "The numbers come from the query." | internal/server/server.go:158 | live: Summarize this comparison showed the template with the table's figures
- "A summary is screened for new numbers." | internal/llm/llm.go:41 | live: "model reply rejected: reply states 93, which is not in the facts"
- "A model's filters are checked against your question." | internal/ask/ask.go:79 | live: "model reply rejected: reply names an unknown plan"; go test ./...
- "Placeholder prices are left out and counted." | internal/rates/rates.go:159 | live tile showed 409 removed; TestPlaceholdersAreExcluded
- "Summarizes the comparison in a few sentences" | internal/server/server.go:134 | walked on the live address

- "1.2 million generated rows held in columns, grouped by billing code" | cmd/rateexplorer/main.go:21 | live: GET /api/meta gave rows 1200000

## Not run

- All Try it steps were walked on the live address.

## Pictures

- pending

## Unsure

- none
