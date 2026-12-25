# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "The model only drafts a plan." | internal/forge/render.go:16 | go test ./... ok; live model run shown as a plan, then checked
- "Plain code does the checking, not the model." | internal/forge/validate.go:54 | go run ./cmd/forge eval: each broken package caught by its check
- "A failed check means no package." | internal/forge/run.go:80 | go test ./internal/forge ok; live Privileged app produced no package
- "Only repairable failures get another try." | internal/forge/run.go:89 | live: Privileged app stopped after one attempt, status page took two
- "A person decides outbound access." | internal/forge/run.go:81 | live: connected run waited, Approve with a typed name passed it
- "New builds are turned away while 8 are running; the eval is not counted." | cmd/forge/main.go:35 | code read
- "The server keeps at most 200." | cmd/forge/main.go:19 | code read
- "a model request carries the sample app's files, the target, failed findings and a random run id" | internal/forge/agent.go:68 | code read

## Not run

- The Dockerfile image build. No zarf binary or cluster was used.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
