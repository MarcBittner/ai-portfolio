# Claims checked: engineering-data-thread

- "Status is worked out on each load from the links, not typed in." | thread.go:123 | published MOD-1 = 3.2: REQ-1, REQ-2, REQ-4 went to Stale evidence; POSTing a "status" field with a version was ignored and status was recomputed from the figure
- "A new model version turns the evidence built on the old one stale." | thread.go:92 | Try it step 2 in the app
- "No simulation runs, and whoever can see an item can publish to it." | store.go:158 | posted TEST-2 = 1 as role=outside: 201, REQ-2 showed verified
- "Each version's hash covers the hashes of its inputs." | thread.go:52 | go test ./... (TestLineageAndHashes)
- "Verify audit log recomputes the version hashes and the log chain." | thread.go:60 | psql update of MOD-1 value: /api/audit answered intact false, altered 1; psql update of audit actor: intact false
- "It does not cover the item records, such as title, owner or access level, or notice that the newest log lines were deleted." | store.go:229 | psql update of REQ-4 title and level: intact true; delete of the last audit row: intact true
- "The claim check is plain rules, not a model." | thread.go:169 | read CheckClaim; no model client in go.mod
- "It does not read the meaning: "REQ-1 is NOT verified by SIM-1" is answered "Supported"." | thread.go:235 | POST /api/agent/check with that claim: supported
- "A figure is compared only when it is in the requirement's own unit." | thread.go:227 | "REQ-1 verified at 3 kg": supported
- "One claim is judged against one requirement, even when the sentence names two." | thread.go:193 | read the loop: one variable holds the requirement, a hidden or missing id returns at once
- "The server filters by access level before it sends." | main.go:46 | GET /api/thread?role=outside: hidden items carry empty title and no figure; go test (TestAccessLevelsOverHTTP)
- "The ids and levels of hidden items are still listed, and the visitor picks the role, so this shows the rules and is no real protection." | main.go:51 | page as Outside partner lists REQ-1 (restricted item) with level controlled
- "Audit log | The latest 12 entries, and a check of the hashes" | main.go:223 | read the loop bound
- "A figure must be above 0 and at most one billion, and a note at most 200 bytes." | main.go:184 | read the guard; test posts -1 and gets 422
- "eight seeded items" | store.go:251 | counted the seed rows

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy with PostgreSQL 16.
- The Docker image was not built. PostgreSQL 15 is what the Dockerfile installs.

## Pictures
pending

## Unsure
