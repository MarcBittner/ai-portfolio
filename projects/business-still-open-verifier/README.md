# business-still-open-verifier

An AI assistant that tells you a restaurant is open when it closed in the spring is the failure that a places API exists to prevent. This page takes the dated evidence about one business (its own site, a map listing, a news item, reviews), lets a model propose a status, and has code recompute it: each source has a weight, evidence loses weight as it ages and is ignored after 180 days, and the larger side wins. The proposal must cite the deciding evidence and the date it is current as of; if everything is stale the status is unknown, not open. Publishing is simulated.

**Live:** https://business-still-open-verifier.demo.tanglement.ai · all data is made up.

## Try this (about three minutes)

1. **The website is still up, the business closed.** Press "Run it": the January official page is past 180 days and ignored; a recent listing flag and a news item say closed, so the status is closed as of 2026-10-02, citing e2 and e3. Press the publish button.
2. **Fresh evidence, all agreeing.** Open, as of the newest cited evidence.
3. **Everything is more than six months old.** Unknown. Under "Bad proposals", press *Call a place open on 8-month-old evidence*: rejected.
4. **A lone review against a fresh official post.** Open: one review does not outweigh the owner. *Let one review outweigh the owner's post* is rejected.
5. **Two equally strong sources disagree.** The page abstains and asks for a verification call.
6. Press **Ask the model first** on any case to see the shared small model propose the status; code verifies it, including that the cited evidence is real and the as-of date is the newest cited.

## Why it is built this way

- Freshness is part of the answer. A place's status is a claim about now, so the response carries its as-of date and its proof.
- "Unknown" is a status an agent can act on (say it cannot confirm); a confident wrong "open" is not.
- Weights and age bands are written down in code, so a disagreement with the answer can be argued about the weights and not about the model.

## Run it locally

```bash
cd projects/business-still-open-verifier
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Policy** (`domain.py`): weights official 3, listing 2, news 2, review 1; recency 1.0 up to 30 days, 0.5 up to 90, 0.25 up to 180, 0 after; equal scores abstain. Today is fixed at 2026-12-08 so the demo is reproducible.
- **Verifier:** cited ids exist, status equals the recomputed side, cited ids equal the fresh evidence on the winning side, as-of equals the newest cited date.
- **Eval:** 10 checks (5 cases incl. one abstain, 5 wrong statuses), `python -m gate.evaluate`.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the deterministic answer when the reply is unusable or fails verification.
