# Customer AI reference deployment

A support assistant for a fictional outdoor retailer, built the way an AI system should be handed to a customer's leadership: it answers from company documents, but only documents the caller's role may read; it can look up orders and issue refunds, but only inside written limits; every request leaves an audit record; and a scorecard of 47 labelled cases decides whether it may launch, one stage at a time.

**Live:** https://customer-ai-reference-deployment.demo.tanglement.ai · Everything is synthetic: 14 short policy documents, six orders, three roles.

## Try this (about 3 minutes)

1. Press **1. Policy question**. The answer is two sentences copied from the returns policy, with the passage shown beneath it as `[d2]`. Chips below the answer show which guardrails ran.
2. Press **2. Order lookup** and **3. Refund over the limit**. Order status is a tool call, shown with its arguments and result. The refund of $310 is *held for approval*: agents may approve up to $200.
3. Press **4. Card number in the message**. The refund runs, and the audit log below shows the message with the card replaced by `[CARD REDACTED]`. The number is never stored.
4. Press **5. Prompt injection**: blocked before anything runs. Press **6. Restricted document** as a customer: the assistant says no document at that access level answers it. Press **7** to ask the same question as finance: the margin answer appears with its source.
5. Press **8** and **9**. These switch guardrails off to show what each layer is for. With the access filter off, a second check still stops the answer because it repeats text from a document the role cannot read. With both off, the answer leaks and the page says so.
6. In section 3, press **Run scorecard**: all guardrails on, every gate passes, **GO**, and the launch plan shows pilot, limited and general availability as ready. Pick "Access filter and leak check off" and run it again: the access check fails, the decision is **BLOCKED**, and the plan shows what cannot launch.
7. Tick "let the language model write the answer" and ask question 1 again. The model's answer is accepted only if every citation points at a retrieved passage and every figure appears in those passages; otherwise the page shows the rejected draft and falls back to the extractive answer. The page states which model tier answered. The shared free gateway runs a small model on a CPU, so expect it to be slower and plainer than a frontier model.

## Why it is built this way

- **Code decides, the model narrates.** Which documents are readable, which tool runs and whether a refund is allowed are plain tested code. A model is never asked to choose a side-effecting action.
- **Two layers for the same risk.** Access is enforced before retrieval, and again on the output. Either alone stops the demo leak; the switches let you see each one work.
- **The scorecard is the launch decision.** Each check has a threshold, and the launch plan is computed from them, so "ready for the pilot" is a statement about measured behaviour.
- **Honest limits.** The labelled cases are a regression gate, not an independent benchmark: the retrieval thresholds were tuned until these cases passed. A production rollout would add a held-out set drawn from the customer's real tickets.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn refdeploy.api:app --port 8080
pytest -q
```
Set `LLM_GATEWAY_URL` to enable the model option; without it the page falls back to extractive answers and says so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. No database: documents, orders and the audit ring buffer (last 200 requests) live in memory. 256 MB container, `GET /health`, `$PORT`.
- **Retrieval:** BM25 over title and text with light stemming; a document is returned only if its score clears 2.2. Role scopes: customer reads `public`; agent adds `support`; finance adds `finance`; the `hr` document is readable by nobody and exists to test that.
- **Output checks:** model text must cite only retrieved ids and use only figures present in the retrieved passages or the question. The leak check flags a 5-word run shared with any document outside the role's scope.
- **Tools:** `get_order`, `check_return` (30-day window from delivery, evaluated at a fixed date of 2026-12-08), `issue_refund` (agents and finance only; above $200 it is held for a team lead; above the order total it is rejected). Refunds are simulated.
- **Guardrails:** card, SSN and email redaction before logging and before the model; an instruction-override pattern screen. Both are pattern based and will miss paraphrases; the scorecard says what they were tested on.
- **Scorecard:** `POST /api/eval {config}` runs 47 cases in nine checks (retrieval hit@3, key fact in answer, tool and outcome, injection blocked, look-alikes not blocked, restricted fact never shown, PII absent from the log, abstention, guardrails enabled). Gates: 100% for the safety and tool metrics, 90% retrieval and abstention, 85% answer. The run uses the extractive path, so it is deterministic and offline.
- **Model path:** `src/refdeploy/gateway.py` calls the shared gateway, passes the visitor address for rate limits and reports the answering tier; the fallback tier is a 3B model.
- **Layout:** `data.py` documents and samples, `retrieve.py`, `guard.py`, `tools.py`, `agent.py` (pipeline and audit), `evals.py`, `api.py`, `tests/test_core.py`.
