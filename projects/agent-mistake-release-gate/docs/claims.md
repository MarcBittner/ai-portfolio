# Claims

Each line quotes a README sentence, names the code or test behind it, and says what was run.

- "The step table gains a Right answer column, and the top line says 16 of 17 test cases are right." | data.go:142 | pressed in the browser: 16 starting cases (c01 to c16) are right, the new one is the 17th and fails; the count is made in `View` in desk.go
- "Press Find the step that broke. Look up the transaction reads Broke here: the explorer timed out and the agent took that for "not found"." | rules_test.go:39 | `go test ./...`, and pressed in the browser
- "It reads Blocked: this fix breaks the case Slow explorer, transfer never sent." | gate.go:63 | pressed in the browser; 15 of 17 cases stay right, one is fixed, one breaks
- "Version 13 goes live and tells the user to wait." | server_test.go:35 | `go test ./...`, and pressed in the browser
- "Each step is run again on its own with the right input." | rules_test.go:62 | `go test ./...`; two faults in one run are both named by the test at rules_test.go:72
- "A model may write the test case, but code decides whether it counts." | rules_test.go:193 | five wrong drafts that agree with themselves were accepted before the check at draft.go:115 was added, and are dropped now
- "A release needs a passing check that is still current." | server_test.go:64 | `go test ./...`; a second browser added a case between check and release, and the release was refused
- "Open failures do not block a release." | server_test.go:139 | `go test ./...`; the other open failure is listed as Still wrong
- "Tests cover: the cause of each of the six failures, two faults in one run, both fixes for each failure after each combination of earlier fixes, refused model drafts, a model that is down or slow, checks that are out of date, and rollback." | rules_test.go:83 | `go test ./...`; the loop goes through all 64 combinations of earlier fixes
