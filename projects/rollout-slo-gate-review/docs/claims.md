# Claims, for the reviewer

- "The model only writes the review." | internal/server/server.go:175 | read doReview; eval needs no model
- "Code decides the alert, the blame and the rollout, and the page labels who wrote the text." | internal/server/server.go:175 | live review step showed "deterministic template"
- "A page needs two windows." | internal/burn/burn.go:72 | live blip: short over, long not, no alert
- "A rule fires when both its long and its short window are over the limit." | internal/burn/burn.go:72 | live blip; a reader sent one minute of errors and it paged
- "A later change is not blamed." | internal/correlate/correlate.go:40 | live slow leak: later sync not blamed
- "A change made more than one minute after the estimated start scores zero." | internal/correlate/correlate.go:40 | read Rank
- "Approval runs nothing." | internal/server/server.go:239 | live approve: simulated line
- "A settings change made a day and a half earlier is blamed." | internal/sim/scenarios.go:36 | live slow leak
- "Scores on 19 generated cases with known answers" | internal/sim/scenarios.go:62 | ./run.sh eval: 19
- "The target is 99.9% over 30 days." | internal/sim/scenarios.go:12 | live page
- "A score of 3 rolls back, 1.5 holds, and fewer than 300 canary requests also holds." | internal/gate/gate.go:12 | read constants
- "14.4 times the normal rate over 60 and 5 minutes pages, as does 6 times over 6 hours and 30 minutes." | internal/burn/burn.go:23 | read Rules
- "Needs Go 1.22 or newer and a C compiler for the race detector." | go.mod:3 | ./run.sh test passed

## Not run

- No model was set up locally. The live demo was used for the review step.
- The Docker image was not built.

## Pictures

Pending.

## Unsure

- None.
