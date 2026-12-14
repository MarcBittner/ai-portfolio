# interview-research-pipeline

A research pipeline for interview preparation, reduced to the part that decides whether it can be trusted: retrieval, grading, cost control, and the queue that keeps a multi-minute run from falling over. Given a company, it fetches public posts from four source types, retrieves the top eight passages for each of six questions (rounds, coding round, system design, behavioral themes, compensation, time to offer), grades every claim in code, and writes a report where each line points at the passage it came from.

**Live:** https://interview-research-pipeline.demo.tanglement.ai · the company, sources and posts are fictional.

## Try it (about three minutes)

1. **Run the research job.** Eleven documents, four of them traps: a 2021 post, a course advertisement, and posts about another company. The report keeps only what survives. Rounds is 4, corroborated by three sites; the one post saying 5 shows as a conflict.
2. **Claims the code refused.** The recorded extractor makes one claim with an invented quote, as a model sometimes does. The grader finds that the quote is not at that place in that source and drops it.
3. **Tight budget.** The large model no longer fits, so the writing call drops to the small tier and the run still finishes inside the budget.
4. **Rate-limited source.** Tick "forum source rate-limits us": the fetch retries with backoff and succeeds on attempt 3.
5. **Dead source.** Tick "review site is down": the job is dead-lettered after 3 attempts, the run ends *partial*, and the report names what is missing (the salary line disappears).
6. **Crash a worker.** A worker dies holding a job. A second worker reaps the expired lock and finishes. The interrupted call appears in the cost table once.
7. **Starved budget.** The run stops researching topics it cannot pay for and says which.
8. **Grader gate.** Run the check, then break it by removing the staleness rule: stale-post recall falls to 0% and the gate blocks.

## Why it is built this way

- **Code decides, the model writes.** Whether a claim reaches the report is decided by checks in code: the quote must sit at the stated offsets of the stated source, the source must be recent, about this company, and not an advertisement. A fact is *corroborated* only when two different sites say it.
- **The queue is Postgres.** Jobs are claimed with `for update skip locked`, retried with exponential backoff, dead-lettered after three attempts, and reaped when a worker's lock expires. Each stage writes its result and its cost in one transaction, so a crash can neither lose a result nor bill twice.
- **Cost is a gate, not a report.** Every model call is priced before it is made. If the wanted tier does not fit the remaining budget the call drops a tier; if nothing fits it is skipped and the gap is shown.
- **Partial is an honest answer.** A dead source or an unaffordable topic ends the run as *partial* with the gap named, never as a complete report with a hole in it.

## Technical details

Next.js (App Router), React, TypeScript, Node. Postgres through PGlite, an in-process build of Postgres, so there is no external database.

| File | Contents |
|---|---|
| `lib/queue.ts` | schema, job claim/retry/dead-letter/reap, stage handlers, run snapshot |
| `lib/retrieve.ts` | BM25 over the fetched documents |
| `lib/extract.ts` | rule-based stand-in for the extraction model, with sentence offsets |
| `lib/grade.ts` | grounding, staleness, company and advertisement checks; corroboration |
| `lib/cost.ts` | model tiers, pricing, budget gate |
| `lib/eval.ts` | labelled cases and per-class gate for the grader |

```bash
npm ci
npm run typecheck && npm test
npm run dev
```

Limits: there is no live model; the extractor is rules plus one recorded invented claim, and the two model tiers and all durations are simulated. The eval labels come from how each case was built, so the gate guards the grader's rules against regressions; it does not measure accuracy on real posts. Embedding retrieval, a real crawler and a vector store are not included; retrieval is BM25 only. All data is made up.
