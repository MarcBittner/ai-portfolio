# Claims: behavioral-health-followup-desk

- "Identifiers are swapped out before the model call." | deid.go:48 | go test ./... with PostgreSQL; live: placeholders for patient and clinician.
- "Some sentences are dropped before sending." | agent.go:127 | TestModelGetsOnlyWhatItNeeds; live: dose and family sentences absent.
- "The model writes, code checks." | agent.go:88 | TestDraftWithDoseAdviceIsRejected; live: a third-person draft was rejected.
- "Crisis phrases stop the agent." | agent.go:188 | TestCrisisStopsBeforeAnyModel; live: stopped after the release.
- "A risky rule change is blocked." | gate.go:116 | go run . eval; live: the simplify change was blocked.
- "A listed phrase found as written means no model call and no drafted message." | agent.go:188 | Test as above.
- "Limit: fourteen written cases cannot show what real notes would do." | gate.go:58 | eval printed cases 14.
- "Three rule changes, each scored on labelled cases." | gate.go:19 | Live page showed three.

## Not run
- Docker image not built here. The budget cap being reached was read and tested in Go, not tried live.

## Pictures
Pending.

## Unsure
Nothing.
