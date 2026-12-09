# architecture-change-board-gate

![Architecture change board gate](docs/screenshot.png)

A principal architect holds sign-off on high-level designs and can block a release that breaks the standards. This page reviews one design submitted to a change board: the components in the request path with their availability, replicas and data handling, and a target SLO. A model proposes the composite availability, the components that block approval, and the decision. Code multiplies the path in integer parts per million and applies the standards, and rejects any proposal that disagrees. Recording the decision is simulated.

**Live:** https://architecture-change-board-gate.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Claims intake, option A.** Press "Run it": the series path misses 99.9 percent, one rules service has a single replica and the document store holds PII unencrypted. Blocked.
2. **Claims intake, option B.** The alternative with a managed rules engine passes; no change is proposed.
3. **Reporting extract.** A modest target that the parts meet; approved as designed.
4. **Four nines on three nines parts.** Each part is fine but the product of the three is not.
5. **Bad proposals.** Five wrong reviews (unencrypted PII approved, weakest part as composite, single replica missed, SLO miss approved, a fine design blocked). Each is rejected with the reason.

## Why it is built this way

- Availability of a serial path is arithmetic, so the board gets the same number from code every time.
- The standards and the SLO are the stack-neutral checks; the same review compares two options before a stack is chosen.
- The reply lists blocking items, the SLO trade-off and a spike a coding agent can take on.

## Run it locally

```bash
cd projects/architecture-change-board-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Composite:** integer product of per-component availability in ppm, rounding down after each multiplication.
- **Standards:** PII must be encrypted at rest; fewer than 2 replicas is a single point of failure; composite must meet the SLO.
- **Verifier:** ids exist, composite, blocker list and decision equal the recomputed values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
