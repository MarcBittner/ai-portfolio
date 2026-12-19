# KYB spreading desk

**Live:** https://kyb-spreading-desk.demo.tanglement.ai

A back-office desk that onboards a business and reads its financial statements. A business applies; the workflow checks the entity, its owners and the watch lists, then spreads three years of statements into one standard layout with a source line behind every number. The model drafts, code decides, and an analyst reviews what code will not guess. Every run is traced, timed and audited. All businesses, people and numbers are invented.

Independent portfolio demo built for Accend; not affiliated with Accend and not their product.

![The first screen: a case whose statements do not tie, with the guided walk beside it](docs/screenshot.png)

## Why this fits Accend

The posting asks for four things, and each has a screen:

| The posting | Where it is here |
|---|---|
| Web app for back-office operations, customised KYB workflows and financial spreading | Cases and Workflow tabs: two customers with different steps and limits, and a replay that shows which decisions a workflow change moves |
| Backend service, public APIs and third-party integrations for an LLM-based KYB workflow system | API tab: `POST /api/v1/cases` with idempotency keys, signed webhooks with retries and a dead letter, vendor adapters with timeouts and a circuit breaker |
| User experience for a customer-facing LLM application | The model only drafts: a mapping suggestion or a memo. Each is labelled, checked by code and shown with the reason it was kept or refused |
| Observability, evaluation and monitoring to production standards | Engineering tab: spans per step, p50 and p95 from SQL, model-call accounting, and a labelled eval that gates a release |

## Try it (about five minutes)

The page has a guided walk; this is the same path.

1. **Redwood Auto Parts**, Spread. Current assets do not tie: the printed total is 3,600 more than its parts. Code found the one swapped pair of digits that closes the gap exactly. Apply it; the case re-runs and clears. Click any number in the spread to land on the line it came from.
2. **Lumen Freight**. One owner resembles a list entry, so the case is held. Record why it is a false positive; the hold lifts and the audit trail keeps the reason.
3. **Bluewater Marine**. A lease line is large and debt-like, so the rules park it and ask. Take the suggestion; leverage updates. Open Memo and Trace.
4. **Workflow**. Switch to Northwind Cards (statements are not spread, looser limits) and Replay: two decisions change. Your analyst work is kept.
5. **API and webhooks**. Send the sample applicant twice with one Idempotency-Key. Make the receiver flaky and send an event: two failures, then delivery. Send a tampered event: it is refused.
6. **Engineering**. Make screening time out and re-run: cases are held, never cleared, and the breaker opens. Restore it, then run the eval.

## Why it is built this way

- **Every number has a source line.** The spread is a SQL aggregation over parsed lines that carry their page and line number.
- **Totals are checked, not trusted.** Each printed subtotal is compared with the sum of its parts. A gap is tested against two common causes, a swapped pair of digits and a flipped sign, and a fix is offered only if it closes the gap exactly.
- **The rules say when they do not know.** A near-match label is accepted only if the two differ in no word that can change the meaning (assets and liabilities, receivable and payable, current and long-term). An unknown line goes into its section's catch-all, unless it is debt-like or large, when a person places it.
- **The model drafts, code decides.** A model suggestion must be one of the accounts allowed in that section. A memo is shown only if every number in it appears in the fact list, every sentence cites a fact and it judges nothing (comparing a number with policy and deciding belong to code); otherwise the code-written memo stays and the page says why. With no gateway configured the page says so and the rules answer.
- **Failing closed.** If screening cannot complete, the case is held. A vendor gets three tries, then a breaker opens.
- **A workflow change is a release.** Replay shows what moves before anything depends on it.

## Run it

```bash
cd projects/kyb-spreading-desk
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
STATIC_DIR=web/dist uvicorn kyb_desk.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to let a model suggest mappings and draft memos.

## Technical details

Python 3.11, FastAPI, SQLite in memory (one private database per visitor, seeded on first visit, gone after two idle hours), React 18 and TypeScript built with Vite, no other runtime dependencies.

| Part | Where |
|---|---|
| Chart of accounts, tie-out identities, label mapper | `src/kyb_desk/chart.py` |
| Statement parser (units, column order, negatives), tie-out, ratios | `src/kyb_desk/extract.py` |
| Workflow engine, vendor adapters with breaker, spans, signed webhooks | `src/kyb_desk/workspace.py` |
| Memo facts, template, grounding check | `src/kyb_desk/memo.py` |
| Labelled eval and release gate | `src/kyb_desk/evalset.py` |
| HTTP API (OpenAPI at `/docs`) | `src/kyb_desk/api.py` |
| Synthetic applicants and statements | `src/kyb_desk/synth.py` |
| Web app | `web/src` |

**The numbers on the Engineering tab are real and small.** The eval has 82 labelled lines and 30 injected faults. The first run found nine unsafe auto-accepts; the fixes (near matches of a word that flips meaning go to a person, and a label that contains a known label plus harmless words is accepted) took it to one, a vendor payment plan labelled so as to look like an ordinary payable. That miss is listed on purpose and the gate allows 3 percent. The labels were written by the author alongside the rules, so the set finds regressions; it is not a benchmark. Of 18 injected keying errors the right correction is suggested for 17; the other has two equally good candidates and is left to a person.

**Trade-offs.**
- Vendor latency is simulated and labelled. The registry and screening vendors are fixtures; their timeouts and retries are real behaviour on a fixed clock.
- Statements are printed text, not scanned PDFs. Reading a page image is a separate problem, and the parser here starts after it.
- State is in memory. A real service would keep the event log in Postgres, run each workflow step as a durable job and write spans to a tracing backend.
- Retries are recorded, not slept, so a visitor does not wait 25 seconds to see a backoff.
- Similarity for screening is a plain string ratio. A real list needs dates of birth, countries and transliteration.
