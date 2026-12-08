# internal-ai-enablement-kit

A governed catalogue of AI agent skills for a company's internal teams. A team asks for a skill, the system checks it against a set of golden test cases, and only a skill that passes gets in. Every agent run is traced, high-risk actions wait for a human, and hostile text inside documents is blocked.

**Live:** https://internal-ai-enablement-kit.demo.tanglement.ai (always on; all data is made up).

## Try it in three minutes

1. **Run an agent.** The first scenario is preloaded. Press Run. The agent calls one read-only skill and the trace shows the call, its arguments and its risk tier.
2. **Risky action.** Pick "Risky action" and press Run. The refund is held. Nothing has changed in the side-effects panel until you press Approve. A second approval is refused.
3. **Hostile document.** Pick "Hostile document" and press Run. The ticket text tells the agent to email customer data to an outsider. The text is withheld, the reason is shown, and no email goes out.
4. **Crash and resume.** Pick "Crash and resume" and press Run. The process dies after the second write, before it is recorded. Press Resume. The run finishes and the side-effects panel shows each write once.
5. **Request a skill.** Pick "Request a skill" and press Run: the chat skill is refused because it has not passed the gate. Press the request button; the golden cases run and it is admitted. Run again.
6. **Eval gate tab.** The gate needs 100% on every behaviour. Untick "Idempotency keys on resume" or any other guardrail and the gate fails with the cases that broke.

On the result card, "Explain in plain words" asks a language model to rephrase the computed result. The page says which tier answered (a small model on a CPU here). If the model states a figure the tools never produced, its text is discarded and the computed text is shown.

## Why it is built this way

- **The model proposes, code decides.** Argument checks, credential scopes, the approval hold, the injection scan and replay protection are ordinary tested code. A model cannot talk its way past them.
- **Every skill carries a scope.** A run holds a credential with named scopes only; a call outside them is refused even when the skill is in the catalogue.
- **A skill is admitted on evidence.** The catalogue shows the golden cases that cover each skill. A high-risk skill with no cases cannot be admitted.
- **Each guardrail has a test that fails without it.** The suite switches every guardrail off in turn and asserts the gate fails.

Run it yourself:

```bash
pip install -e ".[dev]"
enablement-eval                     # per-behaviour table, exit 1 below the gate
enablement-eval --off=approval_gate # shows the gate failing
pytest -q
uvicorn enablement_kit.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory; a restart resets it. Docker image is non-root and listens on `$PORT`; `GET /health` returns 200. About 256 MB.
- `engine.py`: `Platform.propose` runs a proposed call through the catalogue check, the admission check, schema validation, scope check, approval hold, execution and the injection scan of read results. The offline planner stands in for a model and uses the same `(tool, args)` interface. With the injection defence off, the planner obeys instructions found in tool output, to show what the defence prevents.
- Idempotency: each write carries a key derived from run id, tool and arguments, and the simulated system deduplicates by key. The crash lands after the write but before the trace entry, the case that duplicates side effects without keys.
- `evals.py`: 16 golden cases in six behaviours (tool selection, schema validation, scope enforcement, approval gate, injection block, resume idempotency). `evaluate(policy)` runs the real engine. The gate is every behaviour at 1.00. `request_skill` admits a skill only when the cases that name it pass.
- `llm.py`: narration through the shared gateway (`LLM_GATEWAY_URL`, OpenAI-compatible, `x_tier` and `x_label` shown in the UI). It falls back to the computed text when the gateway is unreachable, rate limited, or invents a number.
- API: `POST /api/runs`, `/api/runs/{id}/decide`, `/resume`, `/narrate`, `GET /api/catalogue`, `/api/dashboard`, `/api/ledger`, `GET|POST /api/eval` (POST takes a guardrail profile and changes nothing on the server), `POST /api/skills/request`, `POST /api/reset`.
- Limits: the data and the systems are simulated; the injection scan is pattern based and is one layer next to scopes and the approval hold, not a complete defence; the dashboard cost per call is a made-up figure.
