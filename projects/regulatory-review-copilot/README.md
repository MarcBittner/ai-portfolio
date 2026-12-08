# regulatory-review-copilot

A working slice of a regulatory-document review tool: load a bundle of drug-development documents, pull out key terms, and answer questions where every answer points to the exact page and characters it came from. If the documents do not contain the answer, it says so and hands the question to a human expert instead of guessing. The expert's correction becomes a new test case, and a scored eval decides whether a change to the system is allowed to ship.

The bundle is synthetic and fictional: a protocol with two amendments, a stability report, a clinical safety section, a sideways scanned lab report, an adverse-event listing that contains personal data, meeting minutes and draft labeling.

## Try it (about three minutes)

1. Open the app. The bundle is already loaded on the right.
2. **Extract terms**: press Extract. Ten terms fill in. Click a source button to see the page with the cited characters highlighted. The sample size shows 180, from the second amendment, with the earlier values listed as superseded.
3. **Ask a question**: press the guided question about the pediatric dose. It answers "not found in the bundle", explains why, and queues it for an expert.
4. **Expert review**: open the queue. Confirm the question is not covered, or correct a value. The decision appears in the audit log and is added to the eval set.
5. **Eval and gate**: run the eval. Recall, precision and the false-positive rate are reported per document type. Candidate changes (such as dropping the rerank step or the abstain rule) are blocked by the gate.

The answer engine defaults to a deterministic offline extractor, so results are identical every run. A switch sends the question to the shared free LLM gateway instead; the page states which engine answered and says so when it fell back.

## Why it is built this way

- **Code decides, the model proposes.** A model may suggest an answer and a quote. The answer is shown only if the quote is found in the cited page text. A fabricated quote is rejected.
- **Abstain rather than guess.** The question's terms must be covered by the evidence, weighted by how rare each term is. Below the threshold the system routes to a human.
- **The latest version wins, visibly.** When an amendment changes a number, the newest document is cited and the older values are listed as superseded.
- **Personal data never reaches the index.** Social security numbers, emails and phone numbers are redacted before chunking, so no answer or page view can show them.
- **A change must beat the baseline.** The committed baseline numbers are the gate. Expert corrections extend the question set, so the next change is judged on what the experts found.

## Run it

```bash
cd projects/regulatory-review-copilot
pip install -e ".[dev]"
PYTHONPATH=src uvicorn regreview.api:app --port 8080     # open http://127.0.0.1:8080
python -m regreview.evaluate                              # offline eval and gate, no keys needed
pytest -q
```

Set `LLM_GATEWAY_URL` to the shared gateway to enable the model engine. Docker: `docker build -t regreview . && docker run -p 8080:8080 regreview` (reads `$PORT`, serves `GET /health`, small memory).

## Known limits

- The answer key was written together with the bundle, so the eval measures regressions and the abstain behavior, not general accuracy on unseen documents.
- One baseline question is missed on purpose to keep the numbers honest: the long-term storage temperature falls just under the coverage threshold and goes to the review queue.
- The scanned page is a fixture: its text carries typical OCR errors and a rotation flag, and the repair step fixes the digit confusions. No image OCR runs in this demo.
- The review queue is shared by every visitor and lives in memory; it resets when the container restarts.

## Technical details

- Python 3.11, FastAPI, SQLite in memory, a single-file static UI. No external services required.
- `ingest.py`: OCR digit repair, regex PII redaction, structure-aware units (headings, sentences, table rows with the table header folded into the index text). Spans are character offsets into the repaired, redacted page text; each page carries a content fingerprint.
- `search.py`: BM25 plus hashed-feature embeddings, fused by reciprocal rank, then a rerank on weighted term coverage and bigram matches.
- `agents.py`: a small state graph with six nodes (classify, retrieve, resolve_version, extract, verify, decide) and a per-run trace. The verify node recomputes the cited span against the page text.
- `evaluate.py`: 22 answerable and 6 unanswerable cases in `cases.py`; recall, precision and false-positive rate overall and per document type; six candidate configurations are gated against `baseline.json` (recall and precision no lower, false-positive rate no higher, no document type dropping more than 25 points). `python -m regreview.evaluate --write-baseline` regenerates the baseline.
- `store.py`: review queue, audit log and expert-added eval cases, capped at 300 rows.
- `gateway.py`: stdlib client for the shared gateway, forwards the visitor address so per-visitor limits apply, and surfaces the serving tier.
- Endpoints: `GET /health`, `/api/docs`, `/api/docs/{id}/pages/{n}`, `POST /api/extract`, `POST /api/ask`, `GET /api/review`, `POST /api/review/{id}/decide`, `GET /api/audit`, `GET /api/eval`.
