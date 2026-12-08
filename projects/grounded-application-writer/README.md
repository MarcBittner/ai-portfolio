# grounded-application-writer

Tailored job-application drafts that cannot make things up. You pick a job posting; the app lines up each requirement with a fact in one background file, drafts sentences that must cite those facts, and a checker rejects any sentence that adds a number, a claim or a phrase the source does not support. Requirements with no matching fact stay visible as gaps instead of being papered over.

The candidate and the postings are fictional.

## Try it (about three minutes)

1. Open the app. The first posting is loaded. Press **Draft cover note**. Each requirement is mapped to a fact id, and the Rust requirement shows as a **gap**. The draft has one cited sentence per proof.
2. Switch **Writer** to the model option and draft again. The page says which tier answered (a small fallback model is labelled as such), how many credits the call used, and lists any model sentence the checker rejected. If nothing passes, the offline writer is used and the page says so.
3. Press an **application question** button. The answer is built from the two best-matching facts; a question the file cannot support gets no answer at all.
4. Open **Check a draft**. The text is a bad draft on purpose: an invented 52%, a "Chrome Web Store" claim the fact does not support, a banned buzzword, an invented skill. Press Check and each rejected sentence names the rule it broke.
5. Open **Checker eval**. Six variants of the checker are scored on labelled sentences; any variant that loses recall or raises false alarms is blocked by the gate.

## Why it is built this way

- **Code decides, the model phrases.** The facts, the number check and the verdict come from tested code. A model may reword a fact, never add one.
- **One source of truth.** A sentence with no cited fact id, or an id that does not exist, is rejected.
- **Gaps stay gaps.** A requirement below the match threshold is reported as missing, not stretched.
- **Cost is a feature.** Model calls cost credits per visitor; offline drafts are free; an empty balance falls back to the offline writer instead of failing.
- **A change must beat the baseline.** The checker is judged against `baseline.json`, so loosening a rule shows up as a blocked gate.

## Run it

```bash
cd projects/grounded-application-writer
pip install -e ".[dev]"
PYTHONPATH=src uvicorn appwriter.api:app --port 8080   # http://127.0.0.1:8080
python -m appwriter.evaluate                            # offline eval and gate
pytest -q
```

Set `LLM_GATEWAY_URL` to the shared gateway for the model writer. Docker: `docker build -t appwriter . && docker run -p 8080:8080 appwriter` (reads `$PORT`, serves `GET /health`).

## Known limits

- The labelled sentences were written together with the checker, so the eval measures regressions, not accuracy on unseen text. The false-positive rate is not zero: a faithful paraphrase ("made deploys much quicker") is rejected for using words the fact does not contain.
- The support rule is word overlap, not meaning. A subtle invention built from the source's own words can pass.
- Matching is word overlap weighted by rarity; it has no embeddings.
- Credits are an estimate from text length, not a bill. State lives in memory and resets on restart.

## Technical details

- Python 3.11, FastAPI, a single-file static UI; no database, no external service required.
- `facts.py`: 14 facts, each with search tags and a `forbid` list of claims it does not support (for example "published" on a built-but-unreleased extension); banned phrases live here too.
- `mapper.py`: rarity-weighted token overlap between a requirement and each fact; threshold 0.34, below it the requirement is a gap.
- `checker.py`: per sentence, six checks: citation, numbers (every figure must appear in the cited fact), banned phrases, forbidden claims, word support (at least 60% of content words in the cited fact), and echo (no more than 7 words in a row copied from the posting).
- `writer.py`: offline writer copies matched facts; the model writer sends only the matched facts through the gateway (`gateway.py`, forwards the visitor address, surfaces the serving tier) and the checker filters its output.
- `ledger.py`: per-visitor credits, 30 to start, capped at 500 visitors.
- `evaluate.py`: 31 labelled sentences (14 faithful, 17 flawed) and six checker variants gated against `baseline.json`.
- Endpoints: `GET /health`, `/api/config`, `/api/background`, `/api/eval`, `/api/ledger`, `POST /api/map`, `/api/draft`, `/api/check`.
