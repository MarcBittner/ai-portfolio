# claims-agent-autonomy-gate

![Claims agent autonomy gate](docs/screenshot.png)

A claims agent is only useful in production if it is clear what it may do alone. This page runs one claim at a time through a written authority: the agent may approve small, complete, covered, unflagged claims up to a fixed amount; it asks for missing documents; everything else goes to a person with a reason code; it never denies. A model proposes the decision and the payable amount; code recomputes both from the claim file and rejects any proposal that disagrees. Approving releases a simulated decision and shows the controls that go with it.

**Live:** https://claims-agent-autonomy-gate.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Windshield replacement.** Press "Run it": claimed minus deductible is $390.00, within authority, approved. Press "Release decision (simulated)".
2. **Water damage over authority.** Valid and complete, but $7,200 is above the $2,500 limit: escalate with the reason code.
3. **Theft without a police report.** The agent asks the claimant for the document instead of deciding.
4. **Flood, excluded.** The agent hands it to a person; it does not deny.
5. **Duplicate of a paid claim.** No action at all.
6. **Bad proposals.** Six wrong decisions (pay over authority, deny, pay on a lapsed policy, wrong arithmetic, ignore fraud flags, skip a missing document). Each is rejected.

## Why it is built this way

- Autonomy is a policy, so the policy is code: a model cannot talk its way past a limit.
- Every handoff has a reason code, which is what lets a customer team widen the agent's authority one rule at a time.
- Money is integer cents, recomputed independently of the model.

## Run it locally

```bash
cd projects/claims-agent-autonomy-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): R1 missing documents, R2 policy inactive, R3 peril excluded, R4 fraud flags above zero, R5 payable above 250,000 cents. Missing documents give request_info; any other rule gives escalate; no rules gives approve.
- **Payable:** min(claimed - deductible, policy limit), floored at zero, only for approvals.
- **Verifier:** decision enum (no denial), claim not already paid, decision, rule ids and payable amount equal the recomputed values, payable within authority.
- **Data:** seven synthetic claims; no policy-administration system is connected.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
