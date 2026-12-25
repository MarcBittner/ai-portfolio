# Claims, for the reviewer

- "Code decides what counts." | internal/target/target.go:54 | live hunt: 5 confirmed, 3 dismissed
- "A finding is confirmed when running the input makes the check for that weakness fire." | internal/hunt/hunt.go:72 | live hunt
- "the checks cover five kinds of weakness in a small stand-in world" | internal/hunt/model.go:117 | read Classes
- "The model only proposes inputs." | internal/hunt/hunt.go:79 | live: one "exploit by model", others "by rules"
- "If its input proves nothing, a built-in list of attacks is tried, and the page says which one worked." | internal/hunt/hunt.go:79 | live hunt labels
- "The stored source is encrypted for each job." | internal/vault/vault.go:96 | live rotate and destroy
- "Each job has its own data key, wrapped by a master key that can be rotated." | internal/vault/vault.go:96 | live rotate: version 2
- "findings hold plain copies for display until the job key is destroyed, and whoever has the job id can read them" | internal/server/server.go:183 | local: 8 sources returned before shred, 0 after
- "An edited log shows." | internal/audit/audit.go:51 | live edit a copy: chain fails at entry 3
- "nothing signs the chain, so entries removed from the end, or an edit with the later hashes worked out again, are not noticed" | internal/audit/audit.go:27 | a reader recomputed the hashes of an edited log: check passed
- "Eight sample functions are examined." | internal/target/target.go:28 | live hunt and eval
- "four hunts run at a time" | internal/server/server.go:51 | read
- "Your own input can be up to 500 bytes." | internal/server/server.go:278 | read prove
- "the newest 50 jobs are kept" | internal/server/server.go:24 | read
- "Needs Go 1.22 or newer." | go.mod:3 | go test and eval ran

## Not run

- `go run ./cmd/hunter`: the built binary was run instead.
- No model was set up locally. The live demo used one.

## Pictures

Pending.

## Unsure

- None.
