# Pharmacy claim reject desk

When an insurer rejects a prescription, someone at the counter has to work out why, fix it, and tell the right
person. This desk does the first pass: it picks the fix, writes the message, and waits for a pharmacist to approve.

**Live demo:** https://pharmacy-claim-reject-desk.demo.tanglement.ai

![A rejected refill with the proposed fix and the drafted message](docs/screenshot.png)

## Try it (about three minutes)

1. **RX-1041** is open: a refill rejected as too soon, with a counter note about a trip. Click **Work this claim**.
2. Click **Try an unsafe message**. The checker blocks it and says why. Click **Restore draft**.
3. Type a reason and click **Approve**. The simulated insurer pays the claim, and the audit log records who did what.
4. Open **RX-1047**. A note mentions hives, so the interaction override is locked and the claim goes to the prescriber.
5. Switch to **Harbor Drug**. Each pharmacy sees only its own claims.

All pharmacies, patients, plans and IDs are invented. Nothing is sent anywhere.

## Why it is built this way

- **Code decides, the model writes.** Which fix applies, the earliest refill date and the quantity limit come from
  tested rules. The model only words the message.
- **Every draft is checked.** A message is blocked if it contains a number that is not in the record, names the wrong
  medicine, names any medicine in a text to a patient, gives advice or promises approval. Edits are checked again.
- **A person approves.** Overrides need a written reason. A claim can only be actioned once.
- **It still works without a model.** If the model is slow, unavailable or its draft is rejected, a built-in template
  is used and the page says so.

## Run it

```bash
docker build -t reject-desk .
docker run -p 8080:8080 reject-desk                 # then open http://localhost:8080
```

For development:

```bash
pip install -e ".[dev]"
pytest -q
python -m rxdesk.evals                              # regression gate, offline
PYTHONPATH=src python -m rxdesk.boot && PYTHONPATH=src gunicorn rxdesk.wsgi --bind :8080
cd web && npm install && npm run dev                # React front end with an API proxy
```

## Technical details

| Part | What it is |
|---|---|
| Front end | React + TypeScript (Vite), built into the same container |
| API | Django, served by gunicorn |
| Database | SQLite by default; Postgres when `DATABASE_URL` is set (the test suite runs on both) |
| Model | `LLM_GATEWAY_URL`, any OpenAI-compatible endpoint; unset means templates only |

- `src/rxdesk/resolver.py`: reject code and claim facts to one proposed fix. Handles codes 07, 65, 70, 75, 76, 79, 88.
- `src/rxdesk/drafts.py`: prompt, template and the message checker.
- `src/rxdesk/service.py`: the workflow. Every lookup is scoped to a pharmacy; approval is a conditional update, so
  two simultaneous approvals cannot both succeed.
- `src/rxdesk/payer.py`: a stand-in insurer that re-adjudicates the claim after a fix.
- `src/rxdesk/evals.py`: hand-labelled cases for the rules and the checker. It measures those, not model quality.

What a production version would need and this does not have: sign-in (the pharmacy is a request header here), real
claim transport to a switch, protected health information handling, and a clinical interaction database.
