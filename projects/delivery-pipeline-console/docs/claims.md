# Claims

- "A saving is computed from the pipeline's own graph." | internal/spec/spec.go:362 | ticked two changes: 23 min 45 s became 16 min 5 s
- "A retry runs the failed step alone." | internal/flow/flow.go:234 | broke publish-image, retried: passed steps kept, one step-passed record for publish-image
- "A repeated delivery of a step counts once." | internal/flow/flow.go:115 | TestRedeliveredStepTakesEffectOnce passed
- "The author of a change cannot approve it." | internal/flow/flow.go:171 | pressed Approve as dana: approval-refused record; lee passed
- "The record shows edits." | internal/evidence/evidence.go:36 | edited copy: broken at record 13; same record list with the last three removed: reported intact

## Not run

- The live address: this session's network refuses the host. The Try it steps were run with a browser against the program built here, with a Temporal command-line tool installed from the Go module proxy.
- The first-start download of a Temporal server: not used.

## Pictures

Pending, added by a script.

## Unsure

- "With no Temporal server given, the first start downloads one." is read from the call to StartDevServer in cmd/server/main.go, not run.
