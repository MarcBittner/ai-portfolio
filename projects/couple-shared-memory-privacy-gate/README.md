# couple-shared-memory-privacy-gate

A product that remembers a couple's whole money life has two hard problems: what each partner is allowed to see, and which of several remembered numbers is the current one. This page holds a small shared memory (savings statements, rent, an emergency fund, and one private note per partner) and answers a question from one partner's seat. The model is sent only the facts that partner may see; code then recomputes the visible facts and the newest entry for each and rejects an answer that leaks, uses a stale number, cites something that is not there, or even confirms that a hidden fact exists. Showing the answer is simulated.

**Live:** https://couple-shared-memory-privacy-gate.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **How close are we to the deposit?** Press "Run it" as Alex: the newer savings statement (46,500, November) is used, not the September one, and the next-step list adds the derived number still to save: 33,500 toward 80,000.
2. **Asking about my own private note.** Alex can see Alex's gift budget.
3. **Asking about the other partner's private note.** The answer is "nothing in the shared memory about that", with no hint that a student-loan note exists. Under "Bad proposals", press *Answer from the other partner's private note* and *Say a private fact exists without giving it*: both are rejected.
4. **Two partners entered different numbers.** Same fact, same day, 12,000 against 9,500: the page abstains and tells you to ask both partners, instead of picking one.
5. **Two questions in one.** Rent comes back; the private part does not.
6. Press **Ask the model first** on any case to see the shared small model answer from the visible facts; code verifies it.

## Why it is built this way

- The model prompt is built from visible facts only, and the verifier checks the output again. Neither layer is trusted alone.
- Recency is computed from dates, not left to the model: a stale balance that sounds right is the commonest failure in a memory product.
- When two entries disagree with equal standing, the right answer is a question to the couple, not a guess.

## Run it locally

```bash
cd projects/couple-shared-memory-privacy-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Visibility:** each fact is `shared` or private to one partner; `visible()` is the only place that decides.
- **Verifier:** cited ids exist and are visible, values equal the newest visible entries, cited ids equal the ids used, the answer text names no hidden fact.
- **Eval:** 10 checks (5 cases incl. one abstain, 5 wrong answers), `python -m gate.evaluate`.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the deterministic answer when the reply is unusable or fails verification.
