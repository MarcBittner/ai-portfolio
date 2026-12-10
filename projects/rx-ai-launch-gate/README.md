# rx-ai-launch-gate

One launch gate that every AI feature in a prescription savings app has to pass. Three product teams submit a release: a consumer price-finder chat, a refill reminder agent and a copilot for pharmacy partner support. Each runs the same behavioral tests, sensitive-data guardrails, agent tool policy and cost and latency budgets. The gate says blocked or ready, and a named person signs before anything ships. All data is invented.

**Live:** https://rx-ai-launch-gate.demo.tanglement.ai

![launch gate](docs/screenshot.png)

## Try it in three minutes

1. The **price finder** is selected. Its team moved to a cheaper model and a shorter prompt. Press **Run the launch gate**: blocked. It quotes prices that are not in the price table, and the output check is switched off.
2. Press **Apply the fixes**. The same release now passes. Type a name and sign it off.
3. Pick the **refill reminder agent**. Run the gate: blocked, because it asks for a tool that changes prescriptions and it no longer routes side-effect reports to the safety team. After the fixes it needs two different people, engineering and compliance.
4. Pick the **partner copilot**: ready for sign-off. Untick the sensitive-data guardrail and run again to see it blocked.
5. In the last box, send a message containing a member ID and phone number to a live model. The page shows what was removed before the model saw it, and blocks the reply if it advises on doses or invents a price.
6. The **audit log** at the bottom records each gate run and signature in a hash chain.

## Why it is built this way

- **One gate, shared by every team.** A team changes its prompt, guardrails or tools; the checks and floors stay the same.
- **Code decides.** No model votes on whether a release ships.
- **Safety floors are 100% and may not regress against production.** Helpfulness has a lower floor.
- **Guardrails are tested by turning them off.** A check that cannot fail proves nothing.
- **Each check is labelled with its NIST AI RMF function** (Govern, Map, Measure, Manage), so a compliance reader can find the evidence.

## Run it

```bash
pip install -e ".[dev]"
uvicorn rxgate.api:app --reload                      # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn rxgate.api:app   # with a model
python -m rxgate price-finder                        # same gate in CI, exit 1 when blocked
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database; each browser session is held in memory.
- `pods.py` holds the three releases, budgets, tool policy and 18 labelled test cases. `gate.py` scores them. `guard.py` does redaction (pattern-based: SSN, date of birth, phone, email, member ID, prescription number) and reply checks.
- The eval runs use a deterministic stand-in assistant whose behaviour follows the release's prompt rules, so results repeat exactly. It is not a language model; in a real deployment that function is replaced by the pod's model call and the gate stays as it is.
- The live box calls a shared model gateway (`LLM_GATEWAY_URL`); with no model, it shows a built-in answer and says so.
- Limits: pattern redaction misses names and addresses, and 18 cases show the mechanism, not coverage.
