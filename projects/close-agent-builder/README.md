# close-agent-builder

![close-agent-builder](docs/screenshot.png)

Month-end close is full of rules-based work that accountants know well and cannot automate without an engineer. This demo lets an accountant build an agent for it without writing code, test it, publish it and run it. The agent cannot post to the books until a second person approves.

**Live:** https://close-agent-builder.demo.tanglement.ai (all figures are made up)

## Try it (about three minutes)

1. The page opens with an agent already built. Press **Draft the agent** to have a model build it from the sentence. The page says who drafted it.
2. Press **Try: skip approval**. The review step stays, and the page says why.
3. Press **Try: a threshold that is too loose**, then **Publish**. A test fails and nothing is published.
4. Press **Draft the agent** again with your own sentence, or move and remove steps by hand. Try removing **Controller review** from an agent that posts entries.
5. Publish, then press **Run, and kill the worker while posting**. Approve as the person who ran it (refused), then as the controller. Resume on a new worker: each entry is in the books once.
6. Pause the agent, or switch back to an earlier version.

## Why it is built this way

- **The model drafts, code decides.** The model only picks which checks the agent needs. Code puts the steps in a legal order, reads the thresholds from your words and throws the draft out if it left something out.
- **Rules a user cannot switch off.** Nothing posts without a review after the last check, and the person who ran the agent cannot approve it.
- **No publish without passing tests.** Each version is run against sample months with known answers, then frozen.
- **A crash is ordinary.** Progress is saved after each step and every entry carries a key, so repeating a step never books it twice.
- **Bank text is data.** One sample bank line tries to give the agent orders. It is only ever matched as a line.

## Technical details

Go 1.22, standard library only, one static page, one small container. State is in memory and bounded per visitor.

| File | What it holds |
| --- | --- |
| `agent.go` | The step catalog and the validator |
| `engine.go` | Step runner with checkpoints, the approval gate, idempotent journal writes, audit trail |
| `suite.go` | Sample months with expected findings; the publish gate |
| `draft.go` | Plain English to an agent: model call, coverage check, fixed-rules fallback |
| `server.go` | JSON API, versions, rollback, pause |

The model is reached through a shared gateway set by `LLM_GATEWAY_URL`. Without it the built-in rules draft the agent and the page says so.

In production the workspace would be documents in a database (one per agent version and one per run), the runner would take work from a queue, and the journal would enforce the entry key with a unique index.

```bash
go test ./...
go run . eval      # exits 1 if a shipped agent fails a test
go run .           # http://localhost:8080
```
