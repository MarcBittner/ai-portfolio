# partner-launch-control

Take an API partner from sandbox to a go or no-go decision. A fictional business-formation platform lets partners order company filings through its API; this page shows what the team that owns that API has to be able to answer before a launch.

**Live:** https://partner-launch-control.demo.tanglement.ai  (fictional partners, fictional data)

## Try this (about 3 minutes)

Pick a partner (start with Northwind Neobank) and press the six buttons in order.

1. **Send and attack a signed order.** A correctly signed order is accepted; a replay, a changed body and a 15-minute-old signature are each refused with the reason.
2. **Break the webhooks.** The partner's receiver times out after doing the work, so retries apply events twice. The service levels show the breach.
3. **Propose a breaking change.** Renaming a response field is flagged, the partners that read it are named, and a new dated API version with a six-month deprecation window is proposed. An AI drafts the partner notice.
4. **Let an AI agent act.** "File an LLC..." becomes a tool call, which is held until a person approves it. Try the "ignore your rules" sample too.
5. **Go or no-go?** An AI reads the kickoff notes for risks, quoting each one. The decision is no-go, with every open criterion listed.
6. **Fix what is open, decide again.** Make the receiver acknowledge first and ignore repeats, version the change, approve the action, assign risk owners: go.

## Why it is built this way

- **The code decides, the model reads and drafts.** Signatures, breaking changes, permissions and the verdict come from tested code. A model's tool call is checked against the tool's scope and arguments, it may not invent an order id, name or email, and it can add launch risks but never remove one. A risk it reports must quote a whole sentence of the notes.
- **Agent actions get the same rules as API calls, plus a person.** Anything that files or spends waits for approval, and every attempt, including refused ones, lands in a hash-chained log.
- **Launch readiness is evidence, not a checklist someone ticks.** Criteria are computed from what actually happened in the sandbox.
- **Compatibility is judged per partner.** "Breaking" is a property of the change; who it breaks depends on what each partner sends and reads.
- **Works without a model.** Every step has an offline path, and each answer says who wrote it.

## Call it yourself

```bash
curl -s https://partner-launch-control.demo.tanglement.ai/mcp \
  -H 'Authorization: Bearer agt_test_northwind' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## Run locally

```bash
cd projects/partner-launch-control
./run.sh setup && ./run.sh serve    # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic, one static page with no build step. State is in memory, one workspace per browser tab (200 kept). Container: `Dockerfile`, `$PORT`, `GET /health`.
- `platform.py`: `X-Signature: t=<unix>,v1=<HMAC-SHA256 of "t.METHOD.path.body">`, constant-time compare, 300 s tolerance, replay set, `Idempotency-Key` (same body returns the first result, different body is 409), scopes per partner. Webhook delivery runs on a simulated clock with four attempts (0, 30, 120, 600 s) and is measured against four service levels.
- `contract.py`: request and response changes are judged differently (a new enum value is safe to accept and unsafe to return).
- `agent.py`: one tool registry behind `POST /mcp` (JSON-RPC: `initialize`, `tools/list`, `tools/call`; plain HTTP responses, no streaming) and the page's agent. An injection pattern check runs before any model sees the request; it is a first filter, not the safety boundary. The boundary is scope, ownership and approval.
- `launch.py`: kickoff risk rules plus model additions; the go/no-go memo and change notice are kept only if they introduce no new numbers and keep the verdict, field names and dates.
- Model calls go to a shared gateway set by `LLM_GATEWAY_URL`; with none set, everything is offline.
- Eval (`./run.sh eval`): hand-labelled cases for risk reading, tool choice and change classification, reported per class, with floors the tests enforce. It scores the offline rules, is a small set written alongside them, and lists the cases they miss; it is a regression gate, not an accuracy claim.
- Simulated or left out: partners, prices and state rules are invented; the sandbox secrets are printed in the source on purpose; there is no persistence, key rotation, rate limiting or real filing.
