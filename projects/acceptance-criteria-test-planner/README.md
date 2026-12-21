# acceptance-criteria-test-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A release-planning desk for a QA engineer. Paste a release scope: stories with customer impact, technical risk, release scope and acceptance criteria. The tool ranks what to test first, allocates a test-hours budget across the stories, and says plainly what is covered, what is deferred, and what stays untested if the release ships. It also checks each acceptance criterion: is it measurable, does it cover the happy path, edge cases, the negative path, permissions and data validation, and where the criteria are vague or missing. Each gap becomes a clarification question with an owner, Product or Engineering. A language model may propose extra questions with a quote from the scope and draft the summary; it never decides a score, an allocation, a gap or a verdict.

**Live:** https://acceptance-criteria-test-planner.demo.tanglement.ai. All release scopes are synthetic examples.

## Try it in three minutes

1. Press **1. Billing retry and dunning release** and **Plan the release**. Six stories are ranked by customer impact, technical risk and release scope. With 8 test hours the plan covers S1, S4, S2 and S5; S3 (Invoice PDF download) and S6 (Refund audit log) are deferred, with the shortfall and the untested criteria written out under **Tradeoffs**.
2. Change **Test hours** to 4 and press **Plan the release** again. S4 (Admin refund tool, ranked second) now needs 2.5 h with 1.5 h left and is deferred, while S5 fits in the leftover time. The packing tradeoff is stated, and the deferred list grows to four stories with 7.25 h more needed for full coverage.
3. Read the **Admin refund tool** card. The second criterion ("fast and easy to use") is flagged as vague, so its test case is blocked until Product gives a threshold. The story also has open gaps for edge cases, the negative path, a permission check and data validation; each gap has a question and an owner. **Refund audit log** has no criteria at all and gets questions for both Product and Engineering.
4. Press **Draft clarification note**. The model may add up to three questions, each accepted only if its quote is really in the scope, its owner is Product or Engineering, and it states no number outside the quote; rejected proposals are listed with the reason. It also drafts a summary that is shown only if every number in it is in the computed facts. Without a gateway the template summary is used and labelled.
5. Open **Eval** for the five hand-labelled scopes, the priority and allocation checks, and the question checks.

## Why it is built this way

- **Priorities are arithmetic you can check.** Customer impact, technical risk and release scope each map to a fixed weight; the score and the hours each story needs are printed next to it. No model chooses what comes first.
- **Tradeoffs are stated, not implied.** Every deferred story lists its score, the time left when it was reached, the shortfall, and the criteria and gaps that go untested. A lower-ranked story that fits the leftover hours is called out against the higher-ranked story that did not.
- **Acceptance criteria are checked against a fixed rubric.** Measurable or vague is a word-list test; coverage of happy path, edge cases, negative path, permission checks and data validation is a keyword test on the story and its criteria. Missing coverage is an open gap with a test case marked as blocked.
- **Questions have an owner.** Vague criteria and permission questions go to Product; error paths, data and integration questions go to Engineering. This is the "collaborate with product and engineering" part made concrete.
- **Criteria are checked before tests are designed.** A vague criterion produces a clarification case, not a guessed test. Measurable criteria produce happy path, boundary, negative and, where data is involved, data-check cases.
- **The demo runs with no model at all.** Plan, tests, questions and eval never call a model.

## Run it

```bash
cd projects/acceptance-criteria-test-planner
pip install -e ".[dev]"
uvicorn actp.api:app --port 8060      # open http://127.0.0.1:8060
pytest -q
python -m actp.evaluate               # rewrites eval-report.md, exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-proposed questions and a model-written summary. Without it the rule-based questions and the template summary are shown, labelled as offline.

## Technical details

- **Input format** (`parser.py`). Plain text: `Release:` and optional `Budget hours:` lines, then story blocks separated by `---`. Each block has `Story:`, `Impact:` (high/medium/low), `Risk:` (high/medium/low), `Scope:` (new/change/fix) and a `Criteria:` bullet list. Unknown lines are ignored; bad levels, scopes or budgets raise a clear error and the API returns 422. Up to 30 stories.
- **Scoring** (`plan.py`). Weights: impact high/medium/low = 5/3/1, risk high/medium/low = 5/3/1, scope new/change/fix = 3/2/1. Score = impact × 4 + risk × 4 + scope × 2, out of 46. Ties break by impact, then risk, then scope, then the order in the scope.
- **Hours per story.** `1 + 0.5 × (criteria − 1)`, plus 0.5 for high technical risk, plus 0.5 when criteria are vague or missing, plus 0.25 when criteria are partial. These are stated planning assumptions, not measurements.
- **Allocation** (`plan.py`). Walk the ranked list once: cover a story when its hours fit in what is left, otherwise defer it and record the shortfall and time left. Lower-ranked stories can still fit in leftover time, and the tradeoff is stated.
- **Criteria review** (`criteria.py`). Vague words: fast, quick, easy, user-friendly, intuitive, properly, correctly, as expected, reasonable, appropriate, smooth, seamless, should work, works well, good, nice, simple. Coverage categories: negative path, edge cases, permission check, data validation, plus happy path when any criterion exists. Expected categories come from the story text: always happy path, edge cases and negative path; permission check when admin/role/permission/owner/manager appears; data validation when ledger/record/payout/invoice/report/refund/attribution/audit/database/total/amount/reconcile appears. State: missing (no criteria), vague (an unmeasurable criterion), partial (gaps remain), complete.
- **Test design and questions** (`design.py`). Each measurable criterion gets happy-path, boundary, negative and (where data words appear) data-check cases; boundary and negative wording is chosen from keywords such as retry limits, time windows, amounts and permissions. Each gap adds a blocked "open gap" case and a question; vague criteria add a Product question per criterion; missing criteria add one Product and one Engineering question.
- **Model path** (`llm.py`). Two calls through `{LLM_GATEWAY_URL}/v1/chat/completions`: question proposals (JSON, `max_tokens` 180) and a summary (`max_tokens` 90). A proposed question is kept only if its quote occurs in the scope, the owner is Product or Engineering, it is one sentence ending in `?` under 220 characters, every number in it appears in the quote, and it is not a duplicate. The summary must state no number outside the computed facts. Tier and label are shown; busy, offline, unreachable, invalid-JSON and ungrounded replies fall back to the rule result or template and say so. Guided inputs are fixed and cached by the gateway.
- **Eval** (`evaluate.py`, `eval-report.md`). Five hand-labelled scopes check 70+ story fields and classifications, priority order, allocation at the stated budget and at a tight budget, tradeoff visibility and 11 clarification-question expectations. Gate: every check matches. The scopes and labels are the author's; this checks known phrasings, not real release scopes.
- **Limits.** The keyword rubric does not understand negation or deep semantics ("must not be delayed" can read as time-related); hours are planning estimates; scores are transparent weights, not a prediction of defects; the demo does not connect to a test management system or run tests.
- **Hosting.** One container, 128 MB, no database, state in memory, no files written. Python 3.11, FastAPI, a single static page.
