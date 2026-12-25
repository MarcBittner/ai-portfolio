# Claims

Checked against a local build driven with Chromium and direct requests. The live address was not reachable from the network used.

- "**A cluster that fails a check is not synced.**" | internal/desk/state.go:274 | Sent a sync request past the disabled button: 409, "sync blocked: this cluster fails preflight". The fixes write to the cluster in internal/desk/state.go:182, which is the stated limit.
- "**Sync compares the manifest with what exists.**" | internal/desk/state.go:211 | Deleted an export: the plan listed one call, and Sync restored it with no manifest change.
- "**A speed fix is a change to the manifest.**" | internal/desk/state.go:373 | Pressed the nconnect button: revision 2, out of sync, and the speed stayed at 2400 until Sync.
- "**The diagnosis is plain arithmetic.**" | internal/desk/datapath.go:86 | Worked the numbers by hand: 8 x 1 x 300 = 2400, 8 x 700 = 5600. Fixed only the client: train-shards was then blamed on the network, which is the first limit. Sent a 500 MB/s limit through the API: "the array is at its 8000 MB/s limit", which is false and is the second limit.
- "`train-shards` gets 2400 of the 6000 MB/s it needs, and `llm-checkpoints` gets 5600 of 8000." | internal/desk/datapath.go:10 | Read from the page after the first sync.
- "The page says "Every volume gets the throughput its job needs."" | cmd/desk/web/index.html:51 | Read after the third sync.
- "possible only through the API" | internal/desk/datapath.go:122 | Read: the page offers a limit equal to the need, and has no field for another value.
- "A snapshot is only a name in a list." | internal/desk/state.go:293 | Took a snapshot of a volume whose export was deleted: accepted.
- "the guided path, exits 1 if a step fails" | cmd/desk/main.go:32 | Ran it: seven PASS lines, exit 0. The exit on failure was read in the code.

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- The `git clone` line: the project was run from an existing checkout.
- The Docker image: no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
