# diligence-memo-agent

A document-review agent for project finance. It reads a messy bundle of deal documents, pulls out the terms that matter, shows the exact page and words each term came from, and drafts an investment-committee memo. When the documents do not say something, it answers **"not found"** and puts the question in an expert's review queue. It never guesses.

The bundle is synthetic and deliberately awkward: a sideways scan with smudged text, a lease amended twice, a decoy email quoting an old rent, and a title page carrying a landowner's personal details.

## Try it (about three minutes)

1. **Extract the terms.** Press *1. Extract the terms*. Seventeen terms fill in, each with a document and page. Click the ground-rent row: the right-hand panel opens the scanned second amendment, already turned upright, with the cited words highlighted. The rents it replaced are listed under the value.
2. **Notice the lease term.** It reads *NOT FOUND, needs expert*. The scan's number is smudged. The system does not quietly fall back to the older 40 years; it says a later amendment changes the term and sends it to review.
3. **Ask what the documents never say.** Press *2*. The bundle has no decommissioning bond amount, so you get no answer, the reason, and a new queue item.
4. **Review.** Open *Review queue*. Correct the lease term to 45 years, citing the scanned page. The change is written to a hash-chained audit log and shows up in the *IC memo* tab.
5. **Eval.** Press *3*. Recall and false positives are listed per document type. Press *Break it: no OCR repair*: the scanned amendments now return stale values with confidence, and the regression gate blocks the change.

Answers can also be checked by a free language model (tick the box on the *Ask* tab). The page says which model tier answered, and a model answer is shown only if its quote exists word for word on the page it cites. If the model is unavailable or over its allowance, the page says so and shows the offline result.

## Why it is built this way

- **The code decides, the model narrates.** Values come from tested rules over retrieved passages. A model can propose an answer or write the memo summary, but code checks every quote against the page and every number against the verified terms, and rejects what does not match.
- **"Not found" is a result.** Absent terms, unreadable clauses and unverifiable model answers are routed to a person, with the reason.
- **Per-type numbers, not one score.** A change that helps clean PDFs and hurts scanned amendments shows up as its own row.
- **Corrections are data.** A reviewer's correction must cite a page, is logged, and changes the memo.
- **Confidential by default.** Personal details are redacted before anything is indexed or sent to a model, each customer's documents, queue and audit log are separate, and the audit log detects tampering.

## Run it

```bash
cd projects/diligence-memo-agent
./run.sh setup
./run.sh serve                 # http://127.0.0.1:8010
./run.sh test
./run.sh eval                  # offline; exit code 1 if the gate blocks
./run.sh eval --variant no_ocr_repair
```

Set `LLM_GATEWAY_URL` to the shared free LLM gateway to enable the model checks. Without it everything runs offline and produces the same results.

---

## Technical details

**Stack.** Python 3.11, FastAPI, SQLite (queue and audit log), a single static page. No external services needed. One container, runs in well under 512 MB, listens on `$PORT`, health at `GET /health`.

**Pipeline.**
1. *Ingest* (`ocr.py`, `redact.py`, `index.py`). A scanned page is a character grid rotated by a multiple of 90 degrees with letter/digit confusions. `repair` tries all four rotations and keeps the one with the most common English words, then fixes `0`/`1` inside words (numbers are untouched). Redaction (SSN, phone, email, account number) runs on the repaired text, so every stored offset refers to redacted text. Pages are chunked by section heading; each chunk keeps document, page and character offsets.
2. *Retrieve* (`index.py`). Pure-Python BM25 plus hashed bag-of-trigram embeddings (256 dimensions), fused with reciprocal rank fusion, filtered by document type (a decoy email is never a source for lease terms).
3. *Extract* (`terms.py`, `extract.py`). Each term has a schema entry: document types, retrieval query, a value pattern, and for lease terms an amendment-chain flag. The latest readable amendment governs; earlier values are kept as `supersedes`. If a later amendment touches the topic but its value cannot be read, the term goes to review instead of returning the older value. Every claim is re-checked: `page_text[start:end] == quote` and the value is inside the quote.
4. *Answer* (`ask.py`). Questions route to a term by alias; otherwise a sentence-level search needs at least 80% IDF-weighted coverage of the question's terms, with words absent from the corpus weighted as rare, else it abstains. The optional model returns `{answer, doc, page, quote}`; it is accepted only if the quote is verbatim on that page, its numbers are in the quote, and for chain terms it cites the governing document.
5. *Memo* (`memo.py`). Built from verified and reviewer-corrected claims. Open items are listed as open. The optional model summary is rejected if it contains any number not in the facts.
6. *Review* (`store.py`). Approve (extracted values only), confirm absent (not-found terms only), or correct (must cite an existing document and page). The audit log is append-only per tenant, each entry hashing the previous one; `GET /api/audit` recomputes the chain.

**Eval** (`evalrun.py`, `eval/baseline.json`). A labelled answer key of 17 terms: 13 present and 4 absent. Reported per document type: terms, expected, found, recall, routed (safe misses), false positives (wrong or spurious values) and false-positive rate, plus clean-versus-scanned recall. The gate fails if any type's recall falls or its false-positive rate rises against the stored baseline. Current baseline: recall 1.000 on every type except `lease_amendment` (0.667, one smudged value routed to review); no false positives. Variants `no_ocr_repair` and `no_unreadable_check` exist to show the gate catching a regression. The eval is deterministic and runs offline. The key and corpus are hand-written, so it demonstrates the method on a small fixture, not field accuracy.

**API.** `GET /health`, `/api/bundle`, `/api/doc/{id}/page/{n}`, `POST /api/extract`, `/api/ask`, `/api/memo`, `/api/review`, `GET /api/queue`, `/api/audit`, `/api/eval?variant=`. The tenant is the `X-Tenant` header (`demo-fund` by default; `other-fund` holds an unrelated document and is used by the isolation tests).

**Limits.** The documents are synthetic text with a simulated scan, not images, so the OCR step demonstrates orientation and character repair, not a vision model. Patterns are tuned to this fixture family; a new document type means a new schema entry. SQLite stands in for a production database, and the SQL used is portable. Tenant selection by header stands in for real authentication.
