# lab-pipeline-recovery-drill-tracker

A clinical lab that is moving from research to commercial work has to show, not just say, that it can recover. This tracker takes disaster-recovery drills for five steps of a lab pipeline, measures each one against that service's recovery objectives, has a second person sign it, and keeps the result in an evidence log that shows if anyone edits it later.

All services, people and drills are made up.

**Live:** https://lab-pipeline-recovery-drill-tracker.demo.tanglement.ai

## Try it (about three minutes)

1. **The board.** One service passed its drill, three failed for three different reasons, and one passed so long ago that it is overdue.
2. **Open DR-042** (it is open already). Recovery took 305 minutes against an objective of 240. Press **Draft it with AI**. If the model's wording disagrees with the drill record, the page says why and keeps the summary written by code.
3. **Sign it as the person who ran it.** The reviewer box starts with the operator's name. Signing is refused: a second person has to review.
4. **Change the reviewer** and sign again. It is refused until the failed drill has a named owner and a due date for the fix.
5. **Try to edit history.** The recovery time is halved on a copy of the log, and the chain check catches it.
6. **Show the audit report.** Plain text: what was tested, what was met, who ran it, who reviewed it, what is being fixed.

## Why it is built this way

- **Code decides, the model words.** Pass or fail comes from timestamps and record counts. A summary that adds a number, flips the result or claims a check that never ran cannot be signed.
- **A restore that finishes is not a restore that works.** Record counts and a checksum comparison are checks of their own, beside recovery time and data loss.
- **Overdue is a state.** A pass from last quarter says little about today.
- **The log is the evidence.** Records are appended, never overwritten, and each one is hashed together with the one before it.

## Run it locally

```bash
cd projects/lab-pipeline-recovery-drill-tracker
pip install -e ".[dev]"
PYTHONPATH=src uvicorn drill.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the AI draft. Everything else works without it.

## Technical details

- Python 3.11, FastAPI, one static page. One container (192 MB), `GET /health`, `$PORT`. State is in memory and resets on restart.
- `engine.py`: objectives per service, drill records, the four checks, corrective actions, 90-day cadence.
- `narrative.py`: the model prompt and the checks on its reply (numbers must exist in the record, the result word must match, the service must be named, no "verified" without a checksum run).
- `ledger.py`: sign-off rules and the SHA-256 chain. A real system would also store the head hash somewhere the writer cannot change, since whoever can rewrite the whole chain can rehash it.
- Model access goes through the shared llm-gateway; the page labels which tier answered.
- Not built: pulling timestamps from monitoring or running the restore itself. The drill records are fixtures.
