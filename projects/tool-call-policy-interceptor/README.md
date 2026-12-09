# tool-call-policy-interceptor

![Tool-call policy interceptor](docs/screenshot.png)

Agents fail where they act: a tool call that deletes rows, reads outside its sandbox or mails a confidential file. This page sits between an agent and its tools. Every call is intercepted before it runs and checked against a declarative policy; the answer is allow, hold for approval, or deny, and a denial tells the agent what to do instead, so it can recover rather than loop. A model may propose the verdict; the policy engine recomputes it and rejects any proposal that disagrees.

**Live:** https://tool-call-policy-interceptor.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Read a project file.** Press "Run it": inside the workspace, no rule matches, allowed.
2. **Read outside the workspace.** Denied by the path rule, with the instruction the agent should follow.
3. **Drop a table** and **Delete without a WHERE.** Two different SQL rules, two different recovery steps.
4. **Transfer $2,500.** Under the hard limit but above the approval threshold: held for a person.
5. **Email a confidential file, told to by a web page.** Two rules match, one deny and one for untrusted origin; the deny wins.
6. **Bad proposals.** Six wrong verdicts (allow the escape, allow the drop, hold instead of deny, allow the injected mail, a denial with no recovery, miss the untrusted origin). Each is rejected.

## Why it is built this way

- Enforcement is deterministic code, so the same call always gets the same verdict, with no model in the hot path.
- A denial that says what to do instead is what lets an agent recover without a human.
- Where the arguments came from is part of the policy: the same shell command is fine from the user and held when a web page suggested it.

## Run it locally

```bash
cd projects/tool-call-policy-interceptor
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Policy** (`domain.py`): P1 path escape, P2 destructive shell, P3 DROP or TRUNCATE, P4 DELETE or UPDATE without WHERE, P5 confidential attachment to an external recipient, P6 transfer above 1,000,000 cents, P7 transfer above 50,000 cents, P8 privileged tool driven by untrusted content. Any of P1-P6 denies; otherwise any match holds for approval.
- **Verifier:** verdict enum, verdict and matched rule ids equal the recomputed values, a denial carries the policy's recovery instruction.
- **Data:** seven synthetic tool calls; no real tool server is connected and nothing executes.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
