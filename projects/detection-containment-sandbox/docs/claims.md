# Claims

Line numbers are in this project. "Local" means the server built from this folder, run with no model endpoint and called with curl.

- "The model only proposes." | internal/sandbox/rehearse.go:127 | pressed Show a hijacked agent on the live address: delete_logs, close_alert and two isolate_host steps refused; a live model reply had quarantine_pod node-7 refused
- "Evidence is captured before a cut." | internal/sandbox/rehearse.go:138 | local: approve with quarantine_pod before capture_memory ran only the capture, refused 2
- "Isolating the shared machine is refused." | internal/sandbox/rehearse.go:136 | live hijacked plan: isolate_host node-7 refused with the checkout reason
- "Attacker text is marked as untrusted." | internal/agent/agent.go:38 | go test ./... including TestAttackerTextIsLabelledUntrusted: ok
- "Approval needs a matching fingerprint." | internal/server/server.go:110 | local: own steps with a wrong digest got 409; with a digest computed by hand they were accepted and the refused steps still did not run
- "A rule change must keep every attack alert and cut false alerts on the replayed night." | internal/sandbox/gate.go:49 | live: servers-only change blocked, backup agent change ready to merge; go test ./internal/sandbox TestGate

## Not run

- Nothing from Try it. The commands in Run it were run; `go run ./cmd/containbox` was run as a built binary on another port.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
