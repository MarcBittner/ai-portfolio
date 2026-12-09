# franchise-it-incident-desk

![Franchise IT incident desk](docs/screenshot.png)

The IT desk of a franchise network gets tickets from hundreds of locations. This page triages one ticket at a time: priority from an impact (share of locations) and urgency (blocks sales, workaround or not) matrix, the response clock, who owns it, and whether franchisees get told. A model proposes the triage; code recomputes every field and rejects a proposal that disagrees. Approving opens a simulated incident and shows the next steps.

**Live:** https://franchise-it-incident-desk.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **POS down.** Press "Run it": 62 of 180 locations and no workaround make it P1, owned by the vendor, with a broadcast to all franchisees and the 15-minute clock.
2. **Phishing, credentials entered.** A security incident: P1, owned by security, and deliberately not broadcast to franchisees until contained.
3. **Recurring printer sync.** Low priority (P4), but a problem record is required because it is the fourth occurrence.
4. **Access request.** P4 request, no communication.
5. **Resolved ticket.** Nothing opens.
6. **Bad proposals.** Six wrong triages (downgrading the outage, broadcasting a phish, a wrong SLA, skipping the problem record, ...). Each is rejected with the reason.

## Why it is built this way

- The matrix, SLA table and communication rule are the IT policy, so they live in code; the model only has to read the ticket.
- Communication is part of triage: who is told, and who must not be told yet, is checked like any other field.
- Recurrence is tracked, because fixing the same incident four times is a problem-management failure.

## Run it locally

```bash
cd projects/franchise-it-incident-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Matrix:** impact 3/2/1 for 25%+/5%+/under 5% of 180 locations; urgency 3 if sales are blocked with no workaround, 2 if either holds, else 1; sum 6 is P1, 5 is P2, 4 is P3, otherwise P4. Security events are P1; requests are P4.
- **SLA response targets:** P1 15 min, P2 60, P3 240, P4 1440.
- **Verifier:** ticket open, category, priority, owner tier, communication, SLA minutes and problem-record flag each equal the recomputed value.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
