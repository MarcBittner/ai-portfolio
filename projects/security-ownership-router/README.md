# security-ownership-router

A security team that fixes every finding itself becomes the queue everyone waits in. This shows the other arrangement: a model reads each finding first, code sets its severity and sends it to the team that owns it, a person is asked only where one is needed, and the result is published as numbers an executive can read.

The data is a made-up release-control service on AWS: eight findings, four teams and three feature-flag changes. Nothing is real.

**Live:** https://security-ownership-router.demo.tanglement.ai

## Try it (about three minutes)

1. **Run the AI first pass.** The model calls each finding real, noise or unsure; a set of keyword rules does the same. The page names the model tier that answered.
2. **Decide what is left.** Disagreements and vague findings wait for a person. A critical or high finding is never closed by software. Click **validate team fix** on an open one.
3. **Read the posture.** Share of findings that needed a person, deadline attainment per team, the risk register and a quarterly summary that also says what the numbers cannot tell you.
4. **Draft the customer update** for the cross-tenant finding. It is blocked if it claims an all-clear while the log review is still open, or states a number that is not in the facts.
5. **Verify the log**, then **Tamper with record 2** (add an approver to an unapproved production flag change) and verify again.

## Why it is built this way

- **The model reads, code decides.** Severity, deadlines, routing and what may be closed are plain functions.
- **Two readers.** A second simple reader turns a quiet model error into a visible question.
- **Security validates, teams fix.** Findings go to an owner with a name and a deadline.
- **A log you can check.** Each record carries the hash of the one before, so an edit shows.

## Technical details

- Python 3.11, FastAPI, one static page. API: `GET /health`, `GET /api/state`, `POST /api/triage/{finding}` and `POST /api/brief` (jobs polled at `GET /api/job/{id}`), `POST /api/posture`, `POST /api/log/append`, `POST /api/log/verify`, `GET /api/check`, `GET /api/metrics`.
- Severity: exploited is critical; otherwise exposure (1-3) times impact (1-3): 9 critical, 6 high, 2 or more medium, else low. Deadlines 7, 30, 90, 180 days. Attainment counts confirmed findings that are validated or still inside their deadline.
- Log: SHA-256 over the previous hash plus the record as canonical JSON. Verification against a head hash kept elsewhere also catches truncation. This demo keeps the chain and the head in the page; a real system would store the head where the writer cannot change it, because a writer who controls both can rebuild the chain.
- The server holds no per-visitor state.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0. With the gateway offline or unreachable the rules decide alone and the page says so.
- `GET /api/check` scores the keyword rules per label on 10 findings kept apart from the demo set. One author wrote both, so it is a regression gate, not a measurement.
- Run: `pip install -e .[dev]`, `uvicorn sor.api:app`, `ruff check src tests`, `pytest -q`.
- Deploy contract: `Dockerfile`, `$PORT`, `GET /health`, `oracle.conf` (192 MB).
