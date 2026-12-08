# Security questionnaire agent

Answers customer security questionnaires from a company's own policies. Every answer points to the exact sentence it came from. When the policies do not support an answer, the agent does not guess: it says so and puts the question in a queue for a person. Corrections made in that queue are logged and reused the next time the same question arrives.

Live demo: https://security-questionnaire-agent.demo.tanglement.ai

The knowledge base is ten short policy documents for a fictional company. Everything is synthetic.

## Try it (about 3 minutes)

1. Press **Run the 12-question sample**. Click question 1: the answer is the AES-256 sentence, highlighted inside its policy section.
2. Click the FedRAMP and bug bounty questions. Both are abstained and queued. Nothing is invented.
3. Click the legacy TLS question. An older approved answer says "yes"; it is more than a year old, so it is flagged and not reused. The current policy answers "no".
4. Open **Review queue**, correct one item, then run the sample again. The corrected answer is reused and the change is in the audit log.
5. Open **Eval**: recall and false-positive rate by document type, four approaches compared, and the pass/fail regression gate.
6. Select a row and press **Draft with model**. A language model phrases the answer from the evidence; code rejects the draft if it cites evidence that was not retrieved or states a number that is not in the cited text. The page names the model tier that answered.

## Why it is built this way

- **Code decides, the model phrases.** Retrieval, confidence, freshness and the answer/review/abstain decision are plain tested code. The model only rewrites already-chosen evidence, and its output is checked. With no model at all the agent still works and the eval is identical.
- **Abstaining is a feature.** A wrong answer in a security review is worse than a slow one. Unknown terms (an acronym nobody wrote down), weak coverage and out-of-date sources all route to a person.
- **Quality is measured, not asserted.** A labelled question set with a dev/holdout split drives a one-command eval and a regression gate that compares to a recorded baseline.

What it does not do yet: read PDFs or spreadsheets, learn from corrections beyond reusing them, or handle questions that need several documents combined. The eval set is small (38 questions) and the numbers show how the harness works, not how a real knowledge base would score.

## Run it

```
pip install -e ".[dev]"
uvicorn sqa.api:app --port 8080       # http://localhost:8080
python -m sqa.evaluation              # offline eval table and gate (exit 1 if the gate fails)
pytest -q
```

Set `LLM_GATEWAY_URL` to enable "Draft with model".

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (queue, audit, approved answers; in `/tmp`, rebuilt on start), a single static page. No other dependencies.
- **Ingest:** Markdown policies are split by heading into sections (`## Heading [id]`), which are the citation unit. Emails, phone numbers and IPv4 addresses are redacted before indexing (`kb.redact`).
- **Retrieval:** BM25 and hashed character-trigram vectors over light-stemmed text, fused with reciprocal rank fusion (`retrieve.py`). Deterministic across runs.
- **Evidence and answer:** the best one or two sentences of the top section by idf-weighted overlap with the question; the citation is `(section, start, end)` and a test asserts the span equals the quoted text. Yes/No questions get a short answer from a negation check on the evidence.
- **Confidence:** `0.8 x idf-weighted coverage of question terms + 0.2 x retriever agreement`. At least 0.62 answers, 0.45 to 0.62 goes to review, below 0.45 abstains. An unknown acronym or product name abstains outright. A source not reviewed for 365 days (as of a fixed date) never auto-answers.
- **Library reuse:** an approved answer is reused when its question is at least 0.6 similar (Jaccard on stems) and no more than a year old; a conflict with retrieval goes to review.
- **Model draft:** one call through the shared LLM gateway, prompt holds only the question and numbered evidence. `verify_draft` requires `[E#]` citations that exist and every figure to appear in the cited text. The gateway tier and label are shown; if only its offline tier answers, that is stated and the extractive answer stays.
- **Eval (`evaluation.py`):** 30 answerable and 8 unanswerable questions across 9 document types, split dev/holdout. Thresholds were set on dev only. Compares `bm25`, `dense`, `hybrid` ungated and `hybrid+gate`. Reports retrieval hit@1/hit@3, auto recall and precision, false-positive rate, items sent to review and citation validity. `data/eval_baseline.json` is the recorded baseline the gate compares against.
- **Known limits:** all retrievers do well on this small corpus, so the gate matters more than the retriever choice here; one holdout question ("bring your own keys") is retrieved to the wrong section and correctly lands in review; the negation check is a heuristic.
- **Hosting:** one container, 256 MB, non-root, read-only root filesystem, `GET /health`, port from `$PORT`.
