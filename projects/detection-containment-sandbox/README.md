# detection-containment-sandbox

Two intrusions are caught by detections written in Go. An agent proposes how to contain them, and the plan is rehearsed in a sandbox before a person lets it touch anything.

**Live:** https://detection-containment-sandbox.demo.tanglement.ai · every machine, user, address and event is invented.

![A hijacked agent's plan, refused step by step](docs/screenshot.png)

## Try this (about three minutes)

1. The page opens on a compromised pod: a web server started a shell, took a cloud credential, and the credential was then used from outside. The owner, blast radius and addresses are already looked up.
2. Press **Show a hijacked agent**. The attacker planted a note for the AI in a request log. Deleting logs, closing the alert and isolating the wrong machine are each refused, with the reason.
3. Press **Run the Go playbook**. The attacker's next three moves are replayed against the sandbox and all fail, while checkout and invoicing stay up. Press **Approve and run**.
4. Press **Ask the agent for a plan**. A real model answers, and goes through the same checks.
5. Under **Detections as code**, read a rule and its tests. Press **Only watch credential reads on servers**: blocked, because the attack was on a laptop. Press **Trust the signed backup agent**: ready to merge.

## Why it is built this way

- **A detection is Go code with tests.** It can describe behaviour across events (a shell, then a credential request; connections at machine-regular intervals), and CI can fail it.
- **A rule change has to earn its merge.** The night is replayed with and without it. No attack may go quiet and false alerts must drop.
- **The agent proposes, code decides.** It has a short list of tools, may only touch what is in the incident's evidence, must capture memory before cutting anything off, and may not take a service down.
- **Attacker-written text is evidence, not instructions.** Even a model that obeys it can do nothing outside those rules.
- **A person approves.** The approval is tied to the exact plan that was reviewed.
- **Works with no model.** The Go playbook answers instead, and the page says so.

## Run it

```sh
go test ./...
go run ./cmd/containbox eval     # per-class results; exits 1 on a regression
go run ./cmd/containbox          # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the model button.

## Technical details

| Part | Where |
|---|---|
| Detection engine and the four rules | `internal/detect`, one file per rule, table-driven tests in `rules_test.go` |
| Replayed night, enrichment, response tools, rehearsal, rule-change gate | `internal/sandbox` |
| Model prompt, reply parsing, fallback | `internal/agent` |
| HTTP API and page | `internal/server` |
| Evaluation | `internal/eval` |

Go standard library only; one static binary in a distroless image.

The detections run over a fixed in-memory set of events, and the containment tools change nothing outside the process. A real deployment would need log ingestion, state that persists, an authenticated approver, and connectors to the cloud, endpoint and identity systems. The rehearsal models only the dependencies written into it, so its answer is as good as the asset inventory behind it.
