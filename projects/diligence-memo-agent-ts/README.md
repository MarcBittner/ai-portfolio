# diligence-memo-agent-ts

Precision search over private-capital deal documents, written in TypeScript. Ask a bundle of fund documents for a term and you get the exact page and the exact words behind the answer. If the documents do not say it, you get **"not found"** and the question lands in an expert's review queue. It never guesses.

The bundle is synthetic and deliberately awkward: a sideways scan with smudged text, a lease amended twice, a decoy email quoting an old rent, and a title page carrying a landowner's personal details. A second fund holds an unrelated document, to show that one fund can never see another's pages, queue or audit log.

This is the TypeScript version of `diligence-memo-agent`: the whole core path (OCR repair, redaction, hybrid retrieval, extraction, abstention, review, audit, eval) runs in Node behind Next.js route handlers, with a React front end.

## Try it (about three minutes)

1. **Search.** Press *1. Search the deal room*. Passages come back ranked by a blend of keyword (BM25) and embedding scores, each with its document and page. Open one to see it highlighted on the page.
2. **Extract the terms.** Press *2*. Seventeen terms fill in, each with a document and page. Click ground rent: the scanned second amendment opens upright with the cited words highlighted, and the two rents it replaced are listed under the value.
3. **Notice the lease term.** It reads *NOT FOUND, needs expert*. The scan's number is smudged, so the system does not quietly fall back to the older 40 years; it says a later amendment changes the term and sends it to review.
4. **Ask what the documents never say.** Press *3*. The bundle has no decommissioning bond amount: no answer, the reason, and a new queue item.
5. **Review.** Open *Review queue*. Correct the lease term to 45 years, citing the scanned page. The change is written to the hash-chained audit log and shows up in the *IC memo* tab.
6. **Eval.** Press *4*. Recall and false positives are listed per document type. Press *Break it: no OCR repair*: the scanned amendments now return stale values and the regression gate blocks the change.
7. **Isolation.** Switch *Fund* to Fund B. Its queue, audit log and documents are separate; Fund A's pages return 404.

## Why it is built this way

- **The code decides.** Values come from tested rules over retrieved passages. Every claim is re-checked: the quoted span must sit at the stated offsets of the stated page.
- **"Not found" is a result.** Absent terms, unreadable clauses and out-of-corpus questions are routed to a person, with the reason.
- **Per-type numbers, not one score.** A change that helps clean PDFs and hurts scanned amendments shows up as its own row.
- **Corrections are data.** A reviewer's correction must cite an existing page, is logged, and changes the memo.
- **Confidential by default.** Personal details are redacted before anything is indexed, each fund's documents, queue and audit log are separate, and the audit log detects tampering.

## Run it

```bash
cd projects/diligence-memo-agent-ts
npm ci
npm run dev        # http://localhost:3000
npm test
npm run typecheck
npm run build && node .next/standalone/server.js
```

---

## Technical details

**Stack.** TypeScript (strict), Next.js 15 App Router (route handlers are the API), React 19, TanStack Query for the review queue, Jest with SWC. One container (standalone Next output, Node 22), listens on `$PORT`, health at `GET /health`. No external services and no language model: every answer is a rule applied to a retrieved passage.

**Layout.** `lib/` holds the core and has no framework imports: `ocr.ts`, `redact.ts`, `retrieval.ts`, `terms.ts`, `extract.ts`, `ask.ts`, `store.ts`, `memo.ts`, `evalrun.ts`, `state.ts` (tenant and session scoping). `app/api/*/route.ts` are thin handlers. `app/workbench.tsx` is the client.

**Pipeline.**
1. *Ingest.* A scanned page is a character grid rotated by a multiple of 90 degrees with letter/digit confusions. `repair` tries all four rotations and keeps the one with the most common English words, then fixes `0`/`1` inside words (numbers are untouched). Redaction (SSN, phone, email, account number) runs on the repaired text, so every stored offset refers to redacted text. Pages are chunked by paragraph; each chunk keeps document, page, character offsets and its heading.
2. *Retrieve.* BM25 plus hashed bag-of-trigram embeddings (256 dimensions, MD5-bucketed), fused with reciprocal rank fusion (k = 60), optionally filtered by document type. A decoy email is never a source for lease terms.
3. *Extract.* Each term has a schema entry: document types, retrieval query, a value pattern and, for lease terms, an amendment-chain flag. The latest readable amendment governs and earlier values are kept as `supersedes`. If a later amendment touches the topic but its value cannot be read, the term goes to review instead of returning the older value.
4. *Answer.* Questions route to a term by alias; otherwise a sentence-level search needs at least 80% IDF-weighted coverage of the question's words, with words absent from the corpus weighted as rare, else it abstains and names the missing words.
5. *Review.* Approve (extracted values only), confirm absent (not-found terms only) or correct (must cite an existing document and page). The audit log is append-only per tenant, each entry hashing the previous one; `GET /api/audit` recomputes the chain.
6. *Isolation.* The fund comes from the `x-tenant` header and the visitor's review state from `x-session`; every read and write is keyed on both. Tenant selection by header stands in for real authentication.

**Eval** (`lib/evalrun.ts`, `lib/baseline.json`). A labelled answer key of 17 terms: 13 present and 4 absent. Reported per document type: terms, expected, found, recall, routed (safe misses), false positives and false-positive rate, plus clean versus scanned recall. The gate fails if any type's recall falls or its false-positive rate rises against the stored baseline. Baseline: recall 1.000 on every type except `lease_amendment` (0.667, one smudged value routed to review); no false positives. The key and corpus are hand-written, so this shows the method on a small fixture, not field accuracy.

**API.** `GET /health`, `/api/bundle`, `/api/doc/{id}/page/{n}`, `/api/search?q=&type=`, `/api/queue`, `/api/audit`, `/api/eval?variant=`; `POST /api/extract`, `/api/ask`, `/api/memo`, `/api/review`.

**Limits.** The documents are synthetic text with a simulated scan, not images, so OCR repair demonstrates orientation and character repair, not a vision model. Patterns are tuned to this fixture family; a new document type means a new schema entry. State is in memory and resets on restart; the store's interface is what a Postgres table would replace.
