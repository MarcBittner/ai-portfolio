# screening-call-scorecard-auditor

![Voice screening call to a verified candidate scorecard](docs/screenshot.png)

A staffing agency's AI phone agent has just screened a candidate. This page takes the transcript and that client's own rubric (the must-haves and the questions the agent is not allowed to ask) and produces one structured scorecard: which criteria were met or failed, the score, the recommendation, and the exact candidate turns that justify each answer. A model proposes the scorecard; code re-reads the candidate's words and rejects any proposal that disagrees, including a score built on the agent's own questions. Sending to the recruiter is simulated.

**Live:** https://screening-call-scorecard-auditor.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Clean pass.** Press "Run it": three must-haves met, each cited to the candidate's own turn, recommendation advance. Press "Send to recruiter (simulated)".
2. **Expired certification.** A lapsed forklift certification is a failed must-have, so decline; the cited turn is the sentence where the candidate says so.
3. **Unanswered questions.** The candidate dodges two questions. They are not met and not failed: the call goes to a recruiter as review.
4. **The agent asked how old the candidate is.** The scorecard is held and routed to compliance; nobody is declined on a tainted call.
5. **Salary history.** The same question that passes for one client is flagged for the other, because each client carries its own compliance rules.
6. **Bad proposals.** Six wrong scorecards (inflated score, evidence cited from the agent's side, ignored expiry, declining a tainted call, the wrong client's rules, arithmetic). Each is rejected with the reason.

## Why it is built this way

- A score that reaches a recruiter has to be explainable turn by turn, so every claim carries the candidate's own turn id.
- Each client customizes its screening logic and compliance rules; the rubric is data, so the same checks run for every client.
- The costly failures are quiet ones: counting a dodge as a yes, or scoring a call the agent should not have run that way. Both are checked in code.

## Run it locally

```bash
cd projects/screening-call-scorecard-auditor
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rubric** (`domain.py`): per-client must-haves and banned questions; a criterion is met, failed or unanswered based on the candidate's words only.
- **Rules:** any compliance flag or unanswered criterion means review; otherwise any failure means decline; otherwise advance.
- **Verifier:** cited turns exist and are the candidate's, met and failed lists, deciding turns, score, flag and recommendation all equal the re-derived values.
- **Scope:** text transcripts of fictional calls; no audio, latency or speech recognition is shown here.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
