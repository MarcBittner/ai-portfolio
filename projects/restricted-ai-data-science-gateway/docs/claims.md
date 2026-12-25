# Claims, for the reviewer

- "A workspace with AI off builds no prompt." | internal/gw/assist.go:173 | live and local: 403, 0 bytes
- "The rule is decided before any text is put together." | internal/gw/assist.go:171 | read Assist
- "there is no sign-in, so a visitor can change the rule" | cmd/gateway/main.go:42 | live: changed the policy of a workspace
- "You see the text built for the model." | internal/gw/assist.go:181 | live walk
- "with no model set up, a script drafts the code and nothing is sent, although the panel still says what left" | internal/gw/assist.go:216 | live walk: scripted stand-in under "What left this workspace"
- "The text is checked for private values before it goes." | internal/gw/assist.go:185 | POST with a patient name: blocked
- "It is searched for each value of the columns marked private in the chosen dataset." | internal/gw/assist.go:144 | POST lower-case name and an email of the other dataset: passed
- "The drafter is named." | internal/gw/assist.go:210 | live walk showed both
- "Three invented teams, each with its current rule" | internal/gw/assist.go:59 | live
- "with three sample rows whose private columns are hidden" | internal/gw/assist.go:127 | live walk
- "The log keeps the last 200 entries." | internal/gw/assist.go:204 | read
- "Needs Go 1.22 or newer." | go.mod:3 | go test and eval ran

## Not run

- `go run ./cmd/gateway`: the built binary was run instead.
- No model was set up locally. The live demo answered with one.

## Pictures

Pending.

## Unsure

- None.
