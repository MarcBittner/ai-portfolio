# Claims and how each was checked

P = `internal/preflight`, S = `internal/server`.

- "Some companies run their build server inside their own network, where the vendor cannot log in and look." | README.md:8 | the premise of the demo, not a claim about the code
- "All clusters, logs and services are invented." | P/samples.go:17 | read samples.go and eval.go: the data is literal text there
- "Seven workloads are red." | P/samples.go:66 | counted by hand: migrator, api, web, scheduler, artifacts, dispatcher, otel-collector = 7; browser run
- "then names three root causes" | P/rootcause.go:45 | TestFailedUpgradeNamesRootsNotSymptoms; browser run
- "The check table moves from 5 to 7 of 9." | P/checks.go:65 | by hand: upgrade path, object store TLS, backup and telemetry fail (9-4=5); the values file fixes TLS and telemetry (7); TestFixedValuesSayWhatWasCleared; browser run
- "0 root causes, 1 unexplained" | P/run.go:98 | TestUnexplainedIsNotCountedAsARootCause; browser run
- "Four of six checks fail." and "six of six pass" | P/gate.go:35 | TestReleaseGate; browser run
- "Runs thirteen written cases" | P/eval.go:20 | `go run ./cmd/preflight eval` printed 13/13
- "A failed check that no broken workload points to is put at the top of the note, before anything the model wrote." | S/server.go:88 | TestBackupIsNamedBeforeTheUpgradeWhateverTheModelSays
- "A named root cause needs two matches." | P/rootcause.go:45 | the eval case "misleading log, healthy cluster" (log matches, check passes) stays unexplained
- "It works without a model." | S/server.go:88 | container with no gateway, a closed port and a silent gateway: built-in text each time, the silent one after 60 s
- "A silent gateway takes up to a minute to give up." | internal/llm/llm.go:39 | a listener that never answers
- "A note request passes your IP address to the model gateway as a visitor id." | S/server.go:161 | read the handler: the first x-forwarded-for entry becomes x-visitor-id
- "the server keeps no visitor data" | S/server.go:147 | read the handlers: no store and no file write
- "eight workloads" and "up to 8000 bytes" | P/rootcause.go:10, P/model.go:76 | counted the map; TestOversizedRequestSaysSo and a 9000-character paste
