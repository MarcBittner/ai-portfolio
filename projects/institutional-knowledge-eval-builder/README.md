# institutional-knowledge-eval-builder

Takes an organisation's policy documents and turns them into something measurable. It builds a labelled evaluation set from the documents, scores candidate AI workflows against it, says why each failure happened, and writes an iteration report a customer can read. The question it answers is "is this AI getting better, and how do we know?", before anyone argues about prompts.

**Live:** https://knowledge-eval-builder.demo.tanglement.ai (three fictional customers: a health system's prior-authorization policy, a county benefits handbook, a clinical lab's specimen SOP; nothing here is real data).

## Try this (about 3 minutes)

1. Press **1. Health system: build, score, improve**. The policy documents become eval items, each with its question, gold answer and the exact sentence it came from. Three workflows are scored: v1 (whole-document keyword match) gets under half right, v2 (section retrieval) most, v3 (current revisions only, sentence-level, declines when unsure) all. The table shows each item across all three.
2. Press **2. County office: what failed and why**. v2's failures are classed by cause (answered from the wrong figure in the right section, answered a question the documents do not cover) with a fix proposal for each. The report below lists them in plain words and says what the platform team should hear, based on failures that recur across customers.
3. Press **3. Lab: a stale revision and a conflict**. The old revision of an SOP is still in the index, so v2 quotes a rule that no longer applies; the diagnosis names the cause and the fix. Two current documents also disagree about a critical-result deadline: the eval set stays DRAFT, the affected items are excluded from scoring, and the open item names both sources.
4. Press **4. Show the eval gate**: accuracy per iteration, per question type, the regression check and the known misses.
5. Press **5. Let a model answer (live)**: a free hosted or small fallback model answers the items v2 got wrong, from retrieved excerpts. The page says which model answered, and an answer is kept only if its quote is word for word in an excerpt. Section 5 also asks a model to propose a new eval item for a section; code accepts it only if the quote and answer check out.
6. Paste your own policy text at the bottom: sentences with a time limit, amount, percentage or approver become eval items.

## Why it is built this way

- **The eval set is not allowed to be wrong.** An item enters the scoring set only if its quote is verbatim in a current document, its answer is in the quote, and no other current document states a different value. Anything else is quarantined with the reason.
- **Code decides, the model proposes.** Scores, causes and conflicts are computed by tested code. A model may answer or suggest items; its output is checked against the source before it counts.
- **Failures are classed, not counted.** "70% accurate" does not tell an engineer what to change. Stale revision, wrong figure, wrong section, answered the unanswerable and declined the answerable each have a different fix.
- **It works offline.** No key is needed for the scores, the diagnosis or the report, so they reproduce exactly.

## Run locally

```bash
cd projects/institutional-knowledge-eval-builder
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step; in-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `text.py`: sentence splitting, light stemming, extraction of figures (time limits, dollar amounts, percentages) and approver roles.
- `build.py`: one fact per sentence and value; items for current revisions only, corroborated rules merged into one item with several sources, conflicts found when two current documents state a different value for the same rule (token overlap of the rule text at least 0.6). Question text is the source sentence with the value masked, so generated items test retrieval and extraction, not paraphrase; the customer's own paraphrased questions (`sme` in `data.py`) and unanswerable questions cover that.
- `workflows.py`: v1, v2, v3 as above (BM25 over documents, sections, sentences). v3 applies the customer glossary and declines below a score of 3.5. `judge` classes each result.
- `diagnose.py`: cause, detail and fix per failure; risks from superseded revisions, conflicts and uncovered sections, each with its sources; platform feedback from causes that recur in at least two customers. `report.py` writes the markdown.
- `assist.py`: the model path. The answer prompt asks for JSON with an exact quote; accepted only if the quote is in a retrieved excerpt and the answer is in the quote, otherwise the rules answer and the page says so. Calls go to the shared gateway (`LLM_GATEWAY_URL`); the tier that answered is shown, and the offline tier is never presented as a model.
- `evaluate.py`: gate = every scoring item grounded, mutated bad items (altered quote, wrong answer, missing or superseded source) all rejected, conflicts found only where planted, accuracy rising v1 < v2 < v3, v3 at least 85% for each customer, no item that passed in v2 failing in v3, v3 never citing a superseded revision.
- Limits: the documents and the rules were written together, so the numbers are a regression guard for the pipeline, not a benchmark of a model. Extraction recognises four kinds of fact; free-text policy that carries no figure or named approver produces no items. Known v3 misses are two paraphrased questions whose words are missing from the glossary, and they are shown, not hidden.
