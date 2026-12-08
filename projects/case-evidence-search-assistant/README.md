# case-evidence-search-assistant

Ask questions of a pile of case documents and get answers that point at the exact sentence they came from. If the file does not contain the answer, the assistant says so and puts the question in a queue for a person. It never guesses.

The case is invented: a hardware-store break-in, an incident report and its later correction, a witness interview, a dispatch log, a lab report, a scanned field note, body-camera and phone-record summaries. Names, numbers and addresses are fictional.

## Try this (about three minutes)

1. Open the page. The documents are already loaded; the first one is on the right.
2. Click **When did the alarm first trigger?** The first answer comes from the later correction and is marked as the current one. The original report is listed below it, tagged *amended*. Click either answer to see the source sentence highlighted.
3. Click **Who is the van registered to?** The answer comes from a scanned note; the page tells you it came from a scan.
4. Click **What was the suspect's blood alcohol level?** The page answers *Not found* and adds the question to the review queue.
5. Open **Review queue**, resolve the question by citing real text from a document. A citation that does not exist on the page is refused.
6. Open **Redaction & audit**: phone numbers, emails, dates of birth, SSNs and home addresses were replaced with tokens before anything was indexed, and every action so far is in a hash-chained log. Open **Eval** for recall and false positives per document type and a pass/fail regression gate. Open **Timeline** for every time mentioned in the file, in order, each linked to its source.

The "Answered by" switch can send the question to a free language model through a shared gateway. The model must quote the passage it used; a quote that is not on the page is thrown away. If the gateway is busy or only returns its offline text, the built-in answerer takes over and the page says so.

## Why it is built this way

- Investigators are drowning in documents, and a wrong answer is worse than none. So every claim carries a page and a character range, and code checks that range before the claim is shown.
- Personal data is removed before indexing, so search, answers and the model never see it.
- A person stays in the loop: unanswered questions queue, corrections need a citation, and the log shows who did what, in an order that cannot be quietly rewritten.
- It is a one-off analysis tool, not a platform: one container, no external database, runs offline.

## Run it

```bash
cd projects/case-evidence-search-assistant
pip install -e ".[dev]"
PYTHONPATH=src uvicorn casefile.api:app --port 8080
pytest -q
python -m casefile.evaluate        # prints the eval table, exits 1 if the gate fails
```

## Technical details

- **Stack:** Python 3.11, FastAPI, standard library for retrieval and the gateway client, SQLite for the queue and audit log, a single static page with no build step. Container image runs as a non-root user on `$PORT` and serves `GET /health`; it fits in 512 MB.
- **Pipeline:** `corpus.py` (synthetic documents) -> `pii.py` (regex redaction with consistent tokens, salted hashes in the trail, originals not stored) -> `index.py` (sentence chunks, or speaker-turn pairs for transcripts, with exact character offsets; BM25 plus a hashed-embedding vector fused by reciprocal rank) -> `answer.py`.
- **Answering offline:** a chunk is a candidate only if it covers at least 60% of the question's content stems (and at least two); "when" questions need a clock time or date in the chunk. Up to three claims come back, amended documents last. No candidate means abstain, which writes a queue item.
- **Answering with a model:** the top six chunks go to `POST /v1/chat/completions` of the shared gateway as numbered passages; the reply must be JSON claims, each with a passage number and a verbatim quote. Quotes are located in the passage; claims whose quote is absent are dropped; zero surviving claims means abstain. The response says which tier answered.
- **Verification:** `claim_is_valid` re-reads the page text at the claim's offsets and compares it with the quote; invalid claims are removed before the response is built. A test asserts this for every question in the eval key.
- **Amendment chain:** a document can name its amending document; claims from the amended one are flagged and sorted after the current one; timeline entries are flagged too.
- **Scan:** the scanned note carries OCR metadata (rotation corrected, confidence, low-confidence tokens). The text is pre-recognised in the fixture; no image processing runs. The page says this.
- **Audit:** each row stores `sha256(previous hash | timestamp | actor | action | detail)`. `GET /audit` re-computes the chain and reports the first broken row; a test edits a row and expects the break to be found. The queue is shared by all visitors and capped at 200 items.
- **Eval:** 17 hand-labelled questions (13 answerable, 4 not in the file) written together with the corpus, so it is a regression guard, not a benchmark. Recall is counted when a returned claim cites an acceptable page and contains the expected phrase; a false positive is an answer to an unanswerable question. One answerable question is a known miss, kept in the key: "fingerprint" does not match "print" without a model. The baseline lives in `src/casefile/eval_baseline.json`; the result digest is identical on every run.
- **Endpoints:** `/health`, `/guided`, `/docs-list`, `/docs-list/{doc}/{page}`, `/ask`, `/timeline`, `/review`, `/review/{id}/resolve|dismiss`, `/claims/review`, `/audit`, `/redactions`, `/eval`.
- **Config:** `LLM_GATEWAY_URL` (default: the shared gateway), `CASEFILE_DB` (default `/tmp/casefile.db`).
- **Known limits:** extractive answers are single sentences; no coreference; "who/where" questions are matched by words, not understood; the redaction patterns are US formats.
