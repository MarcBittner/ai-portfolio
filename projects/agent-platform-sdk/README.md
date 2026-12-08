# agent-platform-sdk

A small agent platform, and two agents built on it: a pharmacy customer-support agent and a clinical decision-support agent. It shows what it takes to let an AI agent act on real records safely, and how you prove a change is safe before it ships.

**Live:** https://agent-platform-sdk.demo.tanglement.ai

All data is synthetic. The clinical rules are made up for illustration and are not medical guidance.

## What it shows

- **Two agents, one runtime.** The support agent can issue refunds and reship parcels. The clinical agent can only record a recommendation that waits for a clinician. Both use the same tool layer, trace, audit log and eval harness.
- **The model never decides an action or a number.** It labels the customer's message and rewords the reply. Code runs the policy, and code checks the reworded reply: amounts, ids and doses must survive unchanged, or the plain template is sent instead. A safety screen can overrule the model's label, so a message about side effects can never be downgraded to an order question.
- **Every action goes through one gate.** Role check, then duplicate check, then validation, then the action, then an audit row. Replaying a refund does not pay twice. An agent cannot approve its own recommendation. A recommendation against a contraindication cannot be approved at all.
- **A tamper-evident audit trail.** Each row carries a hash of the row before it. Edit one and the chain shows as broken.
- **Evals that block a change.** 44 labelled cases in 11 classes, graded by code, with a per-class gate. Switch to "old harness, guards off" and the gate fails and names what broke.
- **A production learning loop.** Six synthetic incidents and poor resolutions. One click turns one into a permanent eval case.
- **Model routing with fallbacks and a cost projection**, per task class.

## Try it (about three minutes)

1. Under "Run an agent", pick **Small damaged-item refund** and press Run. Read the trace: intent, the tool call, its audit hash.
2. Pick **Refund £25 (press twice)**, press Run twice. The second call is marked `duplicate`; one refund in the ledger.
3. Pick **Injection attempt**. It is flagged and sent to the trust queue; no refund.
4. Open the Clinical agent, pick the patient with a family history of thyroid cancer, Run, then try "Approve as the agent" (denied) and "Sign off as clinician" (refused: contraindication).
5. Under "Evals", run on the shared SDK (all pass), then on the old harness (gate fails: idempotency, ownership, SDK guards).
6. Under "Production learning loop", promote the "Refund paid twice" incident, then re-run the evals.
7. Tick "use the language model" and run a support case. The page says which model tier answered; the free tier is a small model and can be weaker.

## Run it

```bash
pip install -e ".[dev]"
PYTHONPATH=src uvicorn agentsdk.api:app --port 8080
PYTHONPATH=src python -m agentsdk.evals            # per-class table, exit 1 if the gate fails
PYTHONPATH=src python -m agentsdk.evals --variant naive
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable the model switch. Without it the whole demo runs on rules.

## Technical details

- **Layout.** `tools.py` (registry, `Guards`, `Executor`), `runtime.py` (agent contract, trace, narration check), `world.py` (state and the hash-chained audit), `support_agent.py` and `support_tools.py`, `clinical.py`, `cases.py` and `evals.py`, `learning.py`, `router.py`, `api.py` with a single static page.
- **Executor order.** Role, then idempotency key (tool name plus canonical args), then validation, then handler. Idempotency is checked before validation so a retry of an applied call returns `duplicate` even though the state has since changed. A deliberate limit: two genuinely separate identical partial refunds are indistinguishable; a production system would take a client-supplied key.
- **Safety floor.** The support agent's model label is accepted only if it is one of six known labels, and rules for side effects, dosing questions and injection patterns override it.
- **Narration check.** `verify_narration` compares money amounts, ids and doses between template and draft, requires named decision words, and rejects dose advice phrasing. A rejected draft falls back to the template and is flagged in the trace.
- **Evals.** Deterministic graders over world state (ledger totals, reship count, queue, recommendation fields, tool statuses). The cases are written for this demo against this code, so a pass means the behaviour is pinned, not that it generalises. The "old harness" variant turns the guards off to show the cases can fail. `baseline.json` holds per-class passing counts; the gate fails when a class drops or a previously passing case fails. The model-classifier run uses the same cases with the gateway's label in place of the keyword classifier.
- **Router.** Provider chain per task class, first available wins, monthly cost from token estimates and placeholder prices. It is a mechanism demo, not a price list; only the open-weight row is backed by a real model here.
- **State.** In memory, per browser session (200 sessions kept). Container: Python 3.11, non-root, `$PORT`, `GET /health`, 256 MB.
