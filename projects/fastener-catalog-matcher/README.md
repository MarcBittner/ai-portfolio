# fastener-catalog-matcher

Turns a messy fastener RFQ into a priced quote, explains every match, and sends the doubtful lines to a person instead of guessing.

Industrial distributors receive requests like "500 pcs M8x40 hex bolt, zinc" or "400 hex bolt 3/8-16 x 1". The catalog has more than a hundred near-identical parts that differ by thread, length, grade and finish. A wrong pick ships the wrong bolt. This demo does it in three layers:

- **Parsing and matching are plain code.** Quantity, thread, length, grade and finish are read with rules and checked against the catalog. A line becomes *matched* only when exactly one SKU fits; otherwise it is *ambiguous*, *no match* or *refused*, each with a written reason and a confidence.
- **The model only touches the leftovers.** For ambiguous lines it is asked to pick one SKU from that line's own candidates, in a single short call, and it writes a two-sentence cover note. Its suggestion is shown but never applied: a human approves, with a reason, and the change goes into a hash-chained audit log.
- **Everything the model says is checked.** A SKU id that is not one of the candidates is dropped and shown. A number in the cover note that code did not compute replaces the whole note with the code's own sentence, and the page shows what the model said and why it was rejected.

Certification, load-rating and delivery-promise requests are refused in code before any model call.

## Try it (about three minutes)

The page opens on a five-line RFQ with the code-only result already on screen.

1. **Read the table.** Two lines are matched with a confidence, two are ambiguous, one has no match. Click a row: the panel shows what was parsed, why the line landed there, and the candidate SKUs.
2. **Switch to "+ free LLM" and press Analyze.** The model suggests a SKU for each ambiguous line. The page labels which model tier answered; on the shared free path that is often a small CPU model, and it says so.
3. **Approve a candidate.** Choose a SKU, give a reason, and watch the quote total change and the entry appear in the **Audit log** tab.
4. **Press "Simulate a wrong model answer" and Analyze.** The injected answer cites a SKU that does not exist and a total 18 % too high. Both are caught on screen.
5. **Load "Refusal RFQ".** The line asking for flight-critical certification is stopped by a guardrail before any model call, and the rest of the RFQ is still quoted.

Then open **Eval**: per-class precision and recall on 48 hand-labelled lines, the drift check on model text, and the gate.

## Run it

```bash
pip install -e ".[dev]"
cd web && npm ci && npm run build && cp -r dist ../src/fastener/web && cd ..
PYTHONPATH=src uvicorn fastener.api:app --port 8080      # set LLM_GATEWAY_URL to enable the model
PYTHONPATH=src python -m fastener.evaluate               # offline eval, non-zero exit if the gate fails
pytest
```

## Technical details

- **Stack:** React 18, TypeScript, Material UI and Jotai for the front end (Vite build, served by the API); Python 3.11, FastAPI and in-memory SQLite behind it. One container, 256 MB, `GET /health`, listens on `$PORT`.
- **Front end** (`web/src`): Jotai atoms hold the RFQ text, provider switch, analysis result and selected line; the result table, evidence panel, override dialog, eval and audit tabs are MUI components. The API is five JSON endpoints (`/api/analyze`, `/api/override`, `/api/audit`, `/api/eval`, `/api/config`).
- **Catalog** (`catalog.py`): 106 synthetic SKUs across five families, metric and inch, with readable ids such as `HHCS-M8x1.25-40-8.8-ZN`. Prices, stock and a quantity break (5 % from 500, 10 % from 2000) are code; money is `Decimal`, rounded to cents.
- **Parser and matcher** (`parser.py`, `matcher.py`): regexes for metric and inch threads, mixed-fraction lengths, quantity forms, grade and finish synonyms. Confidence for a unique match is 0.5 + 0.1 per specified field (below 0.75 is flagged for review); for an ambiguous line it is 0.8 divided by the number of candidates.
- **Model use** (`pipeline.py`, `llm.py`): at most two calls per analysis through the shared gateway, one batched pick for up to three ambiguous lines and one cover note. Visitor address is forwarded so the gateway's per-visitor limit applies to the visitor, not the host. Identical guided inputs are served from the gateway cache. If the gateway is unreachable or over its limit the code-only result stands and the page says so.
- **Verification** (`verify.py`): cited SKU ids must be in the line's candidate list (picks) or in the priced quote (note); every number in the note must equal a code value (totals, line totals, quantities, unit prices, discounts, counts) or be a small count up to the number of lines.
- **Guardrail** (`guard.py`): regex rules for instruction injection, certification and load-rating requests, and price or delivery commitments. Matching lines never reach the parser, the model or the quote.
- **Audit** (`store.py`): overrides and events per session, each entry hashed over the previous one; the chain is re-verified on read.
- **Eval** (`evaluate.py`, `cases.py`): 48 lines labelled by hand from the catalog's naming scheme (24 matched, 10 ambiguous, 8 no match, 6 refuse). Gate: class accuracy at least 0.95, exact SKU on every matched line, all 7 wrong narration probes caught, no false alarms on 5 correct ones. A second list of 4 phrasings the parser does not understand (a bare "8mm", an inch size without a thread count) must produce no wrong SKU; today all 4 go to review. The eval runs on the code path only and is identical on every run.
- **Data:** synthetic catalog and RFQ lines; not real prices or stock.
- **Limits:** one fixed catalog, rule-based parsing rather than a learned model, English only. Free-text phrasings outside the rules fall back to human review rather than a guess.
