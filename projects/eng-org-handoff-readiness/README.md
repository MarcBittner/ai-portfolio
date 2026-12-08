# eng-org-handoff-readiness

When a new technical leader takes over an engineering team that handles medical records, the first week produces a list: which systems exist, who holds the keys, which runbooks have ever been used by someone other than their author, which releases have a test in front of them, and whether the people interviewing candidates agree with each other. This demo is that list as a working board, with a model that helps write the follow-up and code that checks what it wrote.

The data is a made-up litigation-data platform: 12 systems, 7 of them holding medical records. Nothing is real.

**Live:** https://eng-org-handoff-readiness.demo.tanglement.ai

## Try it (about three minutes)

1. **Readiness.** Seven milestones for days 30, 60 and 90 start at 0 of 7 met. Press **Mark fixed** on *S02 document-store: root credential held by one person*. The credential milestone moves from 4 to 5 of 12 and the score rises. Fixing the missing runbook on S03 does not make it clean: the runbook now exists but has never been exercised by someone else, so a new finding appears.
2. Press **Draft next step** on S08 (partner portal). Code states the findings. The model words one sentence for the owning team. Code rejects the sentence if it adds a number, weakens a control, or does not start with the owning team. The page says which model tier answered, and shows a rejected draft rather than hiding it.
3. **Release gates.** The record summarizer v15 is blocked by a labelled eval set: dosage 7 of 10 (minimum 90%) and one leaked identifier on 8 cases (no leaks allowed). v14 is allowed. A settlement load is blocked by a reconciliation: 33 rows missing and totals off by 750.
4. **Hiring loop.** One interviewer scores 0.55 above the panel average. Candidate 1 is a hire on raw votes (2 of 3) and not after calibration (1 of 3). Press **Draft debrief**: the draft must name the weakest dimension and agree with the verdict computed in code.
5. **Decision record.** Press **Draft limitations**. The draft must cite the unsigned vendor agreement and the measured leak, and may cite only the listed fact ids.
6. **Check the checks.** Sixteen labelled system cases for the finding rules, and eleven scripted model replies for the draft checks.

## Why it is built this way

- **Code decides, the model drafts.** Findings, milestone counts, gate verdicts and hire votes are plain functions. The model writes one or two sentences and never changes a number.
- **A draft that fails a check is shown as rejected.** Silent fallbacks hide whether the model helps.
- **Release gates are evidence, not opinion.** The summarizer gate is a labelled eval set with per-class minimums; the data gate reconciles rows and totals. Both give a plain allow or block with reasons.
- **Small on purpose.** One container, no database; a visitor's "fixed" list lives in their browser.

## Technical details

- Python 3.11, FastAPI, one static page. API: `GET /health`, `POST /api/readiness` (body: list of fix ids), `GET /api/gates`, `GET /api/hiring`, `POST /api/step/{system}`, `POST /api/decision/D1`, `POST /api/debrief/{candidate}`, `GET /api/job/{id}`, `GET /api/check`.
- Findings rules (`engine.py`): credential held by a person, no owner, no runbook, runbook not exercised by a second person, no named on-call, missing release gate for the system kind (acceptance for services, reconciliation for data, eval set for models), and for PHI systems: no audit log, no encryption at rest, access review older than 90 days.
- Calibration: each interviewer's mean minus the panel mean; a vote is a candidate mean at or above 3.0 after removing that offset; 2 of 3 votes is a hire.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0, 70 tokens, polled as a background job. On the gateway's offline tier no draft is produced and the page says so.
- Eval gate input is recorded outputs of two summarizer releases on a labelled set of 36 cases; no model runs live for it. The self-test cases were written by the author, so they are a regression gate, not a claim about other systems.
- Tests: `pytest -q` (engine, draft checks, API with a stubbed gateway). Lint: `ruff check src tests`.
- Deploy contract: `Dockerfile`, `$PORT`, `GET /health`, `oracle.conf` (192 MB).
