# Pipeline hardening agent

An agent that rewrites risky GitHub Actions workflows and Dockerfiles. A model writes the edits that need
judgement. Plain code decides whether each edit may land.

Live: https://pipeline-hardening-agent.demo.tanglement.ai

## What it shows

- Outside text in a shell script, or pasted into an AI agent's instructions, gets moved into environment variables.
- A single-stage Dockerfile becomes a two-stage build that ships a minimal, non-root image.
- Action tags are pinned to commits, and a missing or write-all job token becomes read-only.
- Anything that needs a person (an unverified install script, an unreviewed action) is left alone and listed.
- A rollout plan across several repositories, and an eval of the scanner and the gate.

## Try it (about three minutes)

1. Press **Harden with the agent** on the triage workflow. Read the attempts, then the diff.
2. Pick **Service Dockerfile** and run it again.
3. Press any button under **Try to get a bad edit past the gate**. Each is rejected with the reason.
4. Press **Plan the rollout**, then **Run the eval**.

You can also paste your own file.

## Why it is built this way

A model is good at rewriting a step and bad at being trusted with one. So it never has the last word: the gate
re-scans the result and checks that the file still does what it did before. A rejected answer goes back once with
the reason. If that fails, or the model is busy, a rule fix is used and the page says so. Commit hashes come from
a reviewed list, never from the model.

The model is a small free one on a CPU. Some of its answers get rejected; the page shows that.

## Run it

```sh
go run ./cmd/pipehard                                          # rules only, http://localhost:8080
LLM_GATEWAY_URL=http://localhost:11434 go run ./cmd/pipehard   # any OpenAI-compatible endpoint
go run ./cmd/pipehard eval
go test ./...
```

## Technical details

Go 1.22, one binary, `gopkg.in/yaml.v3`, distroless image, no database.

| Part | File |
|---|---|
| Rules for workflows and Dockerfiles | `internal/harden/scan.go` |
| Gate | `internal/harden/gate.go` |
| Agent loop, rule fixes | `internal/harden/agent.go` |
| Model client | `internal/harden/gateway.go` |
| Samples and rollout order | `internal/harden/samples.go` |
| Labelled cases and bad edits | `internal/harden/eval.go` |

The gate rejects an edit that:

- adds a finding, or leaves the targeted one in place;
- changes triggers, jobs, step count or which action a step uses;
- pins an action to a commit outside the reviewed list;
- grants a write permission the file did not have;
- takes an outside value out of a script or prompt without passing it through `env`;
- changes what a script runs, apart from replacing an expression with a quoted variable;
- sets an environment variable to anything the step did not already use;
- rewrites an agent's instructions around the untrusted text;
- for a Dockerfile: adds a command, changes the copied paths or start arguments, ships a non-approved base image,
  or starts a file that the build never produced or copied.

API: `POST /api/harden` `{text, rules_only}`, `POST /api/gate` `{before, after}`, `GET /api/samples`,
`/api/attack?id=`, `/api/fleet`, `/api/eval`, `/health`.

Limits: the rules cover the risks listed above, not every one. The checks compare text and structure; they do not
run the pipeline or build the image. The output is a proposal for a person to merge.
