# Which term governs today?

A solar project is financed on its contracts, and the term that matters may sit in the second amendment, or in a page scanned sideways. This demo reads a set of ten fictional project PDFs, works out what each term is today, cites the page and sentence, and says "not found" when the documents do not say.

**Live:** https://interconnect-terms-rag.demo.tanglement.ai

## Try it (about 3 minutes)

1. **Governing terms.** Click "Rent escalator": the original lease says 2.0%, a signed amendment says 2.5% and governs, an unsigned draft says 3.5% and is ignored. Click a citation to read the page.
2. **Ask the documents.** Ask by what date the project must operate before the landowner may terminate. A language model proposes; code checks the quote, the numbers and whether the clause is still in force. Then ask about curtailment, which the documents do not cover.
3. **Try to slip a wrong answer past.** A stale clause, a wrong number and an invented sentence are each blocked.
4. **Deadline risk.** The amended interconnection date is 15 days after the offtake deadline. Untick "read the scanned amendment" and the project falsely looks 90 days ahead.
5. **The gate.** Ship a shortcut such as "newest file wins" and see which question class it breaks. Add a reviewer correction and it becomes a test the next release must pass.

## Why it is built this way

- **Code decides, the model proposes.** Which document governs, dates, margins and damages come from tested code.
- **An unsupported answer cannot reach the reader.** Anything that fails a check is blocked or routed to an expert.
- **Scored per class.** An average hides a broken scanned-document path; the table does not.
- **Less leaves the building.** Names, phone numbers, emails and account numbers are redacted before a model sees a page, and the page shows exactly what was sent.

## What is and is not shown

The documents, the market comparison and the project history behind the risk model are synthetic. The 20 questions and the extraction patterns were written together against the same documents, so a passing score shows that the gate works, not how accurate this would be on real deal documents.

## Technical details

Python 3.11, FastAPI, one static page. `src/ictrag/`:

| File | What it does |
|---|---|
| `ingest.py` | pypdf text; image pages go through tesseract at four rotations, keeping the most confident |
| `terms.py` | document status and dates, duplicate detection, supersession chain, cited spans; an unreadable date abstains |
| `retrieve.py` | BM25 over pages, optionally limited to signed documents with later ones ranked higher |
| `ask.py` | retrieval, redaction, model proposal, six release checks |
| `risk.py` | scikit-learn gradient boosting on a discrete-time hazard (handles censored projects); Brier score and calibration on a holdout |
| `evalrun.py` | 20 questions in five classes, gate against `data/baseline.json` |

The model is reached through a shared gateway (`LLM_GATEWAY_URL`); the page prints which tier answered. With no gateway, free-form questions are routed to an expert and everything else works.

```bash
pip install -e '.[dev]'
python -m ictrag.evalrun        # per-class table and gate, exit 1 on failure
pytest -q && ruff check src tests
uvicorn ictrag.api:app --port 8080
```

Install `tesseract-ocr` to OCR the scan; without it a committed copy of the OCR text is used and labelled. `scripts/make_docs.py` regenerates the PDFs (needs reportlab).

Not covered: handwriting and redline layouts, learned retrieval or extraction models, tenant isolation and persistence.
