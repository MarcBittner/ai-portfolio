# Claims checked for README.md

- "Forecasts and decisions come from Go code." | internal/guard/request.go:66 | `go run ./cmd/guardrail eval` ran with no gateway: 9 of 9 verdicts as labelled.
- "A change to more than three resources is not applied." | internal/guard/service.go:135 | live page: Apply on four nodes: "Refused: this change touches 4 resources and the limit is 3".
- "A denied request cannot be granted." | internal/guard/service.go:192 | local POST to grant a denied request: refused. Six payments requests each judged against the same forecast were all granted, hence the limit.
- "The team's forecast falls from $62,063 to $48,863." | internal/guard/service.go:146 | live page: budgets table before and after applying both parts.
- "Press **Approve**, then **Apply (simulated)**: refused, because four resources exceed the limit of three." | internal/guard/findings.go:11 | live page, same message.
- "A spike needs the last three days to be at least 1.5 times the earlier level and $50 a day higher, and one that idle nodes mostly explain is not listed." | internal/guard/findings.go:118 | read the code.
- "The policy denies a parsed count outside 1 to 64 or a parsed length outside 1 to 90 days, and a forecast over budget." | internal/guard/request.go:71 | second reader: 91 days and 65 instances denied, 90 and 64 allowed
- "and one where idle cost is at least 80% of the rise is not listed." | internal/guard/findings.go:121 | read the branch

## Not run
- The Dockerfile was not built.
- On the live page the draft text was not captured; the button was pressed.

## Pictures
- pending: docs/main.webp and docs/after.webp

## Unsure
- none
