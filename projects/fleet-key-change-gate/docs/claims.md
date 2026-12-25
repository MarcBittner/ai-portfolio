# Claims

- "Two applies, with proof in between." | internal/removal/removal.go:28 | live walk: remove refused for quill-03 and tern-05, accepted after key by hand and wake
- "Two sources for who uses a key." | internal/gate/gate.go:300 | read; go test ./internal/gate ok
- "The limit: it has login rules for 17 resource types and judges the removal or replacement of other types when the fleet list names them." | internal/gate/gate.go:193 | counted the table in internal/gate/kinds.go; read
- "One set of rules." | internal/gate/run.go:10 | go test ./test -run PageAndCommand ok with Node 22
- "Read the verdict for the rename plan: 41 of 60 sensors at 5 customers." | internal/gate/words.go:379 | keygate on the sample plan and list; live page
- "Sensors are refused with 401 and alerts fire, while the list **What the cluster says** stays green." | rules/alerts.yml:17 | live walk: 40 refused and 1 asleep, first alert after 13.0 s
- "After four minutes without a press on a button that changes it, the fleet goes back to healthy." | cmd/control/main.go:34 | read; reader saw a reset after 243 s with only reads
- "It ends with 0 for pass, 2 for refused, 3 when a person has to confirm and 1 on an error, such as a file it cannot read." | cmd/keygate/main.go:74 | built program on the sample plans

## Run
Live address (fleet-key-change-gate.demo.tanglement.ai, same app as the .dev one): Try it steps 1 to 4 and Check your own plan (no request with a body was sent). The change record was opened on a local copy. Local: the Run it build, go test with Node 22 for the WebAssembly test.

## Not run
The Docker build. Vitest.

## Pictures
Pending.
