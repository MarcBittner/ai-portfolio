# booking-call-review-desk

![A failed booking call, the checks run by code, and the replayed fix](docs/screenshot.png)

An AI voice agent answers leads for a moving company and books moves. When a call goes wrong, someone has to find it, work out why, fix it, and make sure the fix does not break the calls that were fine. This page does that loop: a model reads the transcript and the tool log and names the failure; code re-derives it from the same records and rejects a wrong answer; the matching fix is replayed over every call before anyone ships it.

**Live:** https://booking-call-review-desk.demo.tanglement.ai · all data is generated and fictional; shipping a fix is simulated.

## Try this (about three minutes)

1. **Phantom booking.** The first call is open: the calendar write timed out and the agent said "you're all booked". Press "Run it": the failure, the turn that proves it, and a code fix replayed over all calls. Press "Ship the fix to this branch (simulated)".
2. **Invented price.** The agent states a number that no quote lookup returned.
3. **Piano, no handoff.** A job that needs a person never reaches one.
4. **Wrong branch.** A local-only branch sells a long-distance move. The same words from the other branch are correct.
5. **A clean booking.** No fix is proposed, and every fix is checked against calls like this one.
6. **Bad proposals.** Five wrong reviews (believing the agent, the wrong fix, the wrong turn, the wrong branch's rules, flagging a good call). Each is rejected with the reason.

## Why it is built this way

- The agent's own words are not evidence that anything happened; the tool log is. "Booked" counts only after the job was written.
- Each fix is labelled code, config, workflow or prompt, because many call failures should not be fixed with more prompt text.
- Locations differ, so branch rules are data and one set of checks serves all of them.
- A fix that stops one bad call and blocks two good ones is a regression; the replay shows both numbers.

## Run it locally

```bash
cd projects/booking-call-review-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Detectors** (`domain.py`): `violations()` walks turns and tool results in order: booking confirmed before a successful `create_job`; a dollar amount absent from `get_quote`; a specialty item or request for a person without `transfer_to_person`; long distance offered where the branch flag is off; a request to book with no `get_slots`.
- **Replay:** each fix maps to one detector, run over every call; a fix that fires on a call with no violation is refused.
- **Verifier:** failure code, proving turn and fix must equal the re-derived values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every call plus every bad proposal, offline. Gate: all pass. The calls are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** text transcripts only, no audio or speech recognition; detectors are pattern-based and sized to these calls; restart clears the audit list.
