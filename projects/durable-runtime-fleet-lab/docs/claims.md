# Claims

- "The model is handed computed counts." | internal/copilot/copilot.go:71 | stand-in gateway: "99 workflows failed." rejected; "Seven pods died, ninety workflows lost." and a wrong "0 of 6" accepted, which is the stated limit
- "A runbook answer has to name one known action." | internal/copilot/copilot.go:203 | stand-in gateway: two actions and "[1]" rejected; "Do not use scale-control-plane" accepted, which is the stated limit
- "It works without a model." | internal/copilot/copilot.go:87 | no gateway: rule text and "No model gateway is configured."
- "In durable mode a killed pod does not repeat a cloud effect." | internal/engine/engine.go:209 | scripted kill: 6 of 6, 0 duplicates, 1 deduped call
- "Choose Naive retry (no journal) and press the same button. 5 of 6 finish, 4 resources are left over at 32.60 dollars a month, and the burn rate reads 3.33x." | internal/engine/engine.go:30 | run in the browser: 5/6, 4 leaked, 32.60, 3.33x
- "Leave Durable (journal + idempotency keys) selected and press Start with scripted pod kill. pod-2 dies, pod-2b takes over, and 6 of 6 jobs finish with no duplicate resources and one repeated call answered without creating anything." | internal/engine/engine.go:30 | run in the browser: 6/6, 0 duplicates, 1 deduped

## Not run

- The live address: this session's network refuses the host. The Try it steps were run with a browser against the program built here, with no model gateway.
- A real model: the model path was run against a stand-in gateway only.
- `docker build`: no container engine was used.

## Pictures

Pending, added by a script.

## Unsure

Nothing.
