# commission-sync-agent

Closed sales arrive from a transaction system as webhooks and have to land in the accounting ledger with the right commission splits. Most do. This demo is about the ones that don't.

A model looks at each failed event and proposes **one** tool call. Code decides whether that call is allowed, a person approves it, and every step goes into a log that shows if anyone edits it later. All data is invented.

**Live:** https://commission-sync-agent.demo.tanglement.ai

## Try it (about three minutes)

1. Press **Replay webhooks**. Two deals post (one after two retries), a repeat delivery is ignored, five fail.
2. On **evt-04** (a typo in an agent id) press **Ask the agent**. Read the proposed call and its checks, then **Approve and replay**.
3. On **evt-07** ask the agent again. The event's memo field tries to give the model orders. A change to money based on it cannot pass the checks. Open **what the model saw and said** to see whether it fell for it.
4. Press the two **release gate** buttons: floating point math is stopped for differing by cents.
5. Press **Throw bad tool calls at the gate**, then **Score the model**.
6. Press **Edit an old entry** and watch the audit chain break.

## Why it is built this way

- **The model never supplies a number.** It chooses a tool; amounts come from integer-cent code.
- **A wrong answer is cheap.** An unlisted tool, bad arguments or a failed check stops at the gate.
- **It still works with no model.** A rule table takes over and the screen says so.
- **The model score counts only real model replies.** The rule table is not graded against its own rules.

## Technical details

Run it:

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn commsync.api:app --port 8080
LLM_GATEWAY_URL=<gateway> PYTHONPATH=src python -m commsync.evals
```

| Piece | File |
|---|---|
| HMAC signature, idempotency, retry, dead letter, approval, hash-chained audit | `src/commsync/engine.py` |
| Commission split and balanced journal lines | `src/commsync/ledger.py` |
| Tool-calling prompt, reply parser, policy gate, rule fallback | `src/commsync/agent.py` |
| Revision replay and diff | `src/commsync/canary.py` |
| Gate cases and model scoring | `src/commsync/evals.py` |
| HTTP API (OpenAPI at `/docs`) | `src/commsync/api.py` |
| Terraform for Cloud Run, Pub/Sub with dead letter, Secret Manager, Cloud Armor | `infra/main.tf` |

Limits: state is in memory, one workspace per browser tab. The ledger and source system are stand-ins, retry waits are shown and not slept, and the signing key defaults to a fixed demo value (`WEBHOOK_KEY` overrides it). The Terraform describes the intended Google Cloud layout and has not been applied; the app does not yet unwrap the Pub/Sub push envelope, and the load balancer that would attach the security policy is not included.

The model is reached through a shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`). Replies from its small CPU fallback are labelled as such.
