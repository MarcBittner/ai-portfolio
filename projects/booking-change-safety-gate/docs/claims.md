# Claims: booking-change-safety-gate

- "Rules decide, and the model writes only the review." | internal/review/review.go:45 | ./run.sh eval: 19 of 19, with no model. Live: analysis shown before any review.
- "A paging alert needs both windows." | internal/burn/burn.go:71 | Live: patching blip showed short windows over, long ones not, and nothing to approve.
- "A change after the detected start of errors is not blamed." | internal/correlate/correlate.go:40 | Live: the later deploy read "happened after the degradation began". Read the one-minute tolerance.
- "A draft with an unfamiliar number is thrown away." | internal/llm/llm.go:52 | ./run.sh test passed (llm tests). Live: a model review passed the check.
- "Approving runs no command." | internal/server/server.go:228 | Live: approve showed "Simulated:" and an audit line. Read the handler.
- "Alert rules: three pairs of long and short windows, for a 99.9% target." | internal/burn/burn.go:22 | Read the three rules; the live burn table showed them.

## Not run
- The review with a busy or rejected model was not seen; read in the code and the tests.

## Pictures
Pending.

## Unsure
Nothing.
