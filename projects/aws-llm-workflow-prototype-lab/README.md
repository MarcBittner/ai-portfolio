# aws-llm-workflow-prototype-lab

An analyst has an idea: read this week's field reports, flag the ones a person must act on now, and brief the shift lead. This lab writes that idea in Python as a workflow that follows AWS's shape (S3, Lambda, DynamoDB, Athena, Bedrock), runs it as a quick prototype, then runs the same code hardened for production, so the difference is visible instead of described.

**Live:** https://aws-llm-workflow-prototype-lab-demo.tanglement.dev (synthetic data; the AWS services are in-memory stand-ins)

## What it shows

- **Proof of concept in Python.** One loop over 240 synthetic reports: land the raw week, parse and score each report, store the result, query it with SQL, brief the lead. It answers the question, and it stops at the first bad record.
- **The same code made production-grade.** Per-report retries for throttling, an idempotency key on every write, and a dead-letter queue for records that can never succeed. Nothing is silently dropped: processed plus set-aside always equals received.
- **An LLM step with a check.** A model words the shift briefing; code rejects it if it uses a number or site that the run did not produce. If the model is unavailable or rejected, the page shows the code-written briefing and says so.
- **Overhead, counted.** Hand-tagging minutes replaced (stated assumption: 2 minutes a report) and a list-price cost estimate per run.

## Try it (about 3 minutes)

1. Read **The workflow**: five stages, each named for the AWS call it makes.
2. Press **Run the prototype**. It stops at report R017 with 223 reports never looked at.
3. Press **Run the production version**. 234 are processed, 3 are retried after a throttle, 6 malformed ones sit in the dead-letter queue by id, and the briefing says so.
4. Tick **let a model word the briefing** and run again. The label under the briefing says whether a model wrote it and whether the checks passed.

## Why it is built this way

Most automation starts as a script that proves an idea. What makes it usable by someone else is not more AI but the boring parts: what happens to the bad record, the retry, the repeat run. The lab keeps those parts small and visible, and keeps the model on the one job it is good at, wording a result that code has already computed.

## Technical details

- Python 3.11, FastAPI, one static page. All data is synthetic and generated deterministically.
- `cloud.py` holds in-memory stand-ins named after the boto3 calls the workflow makes (`put_object`, `put_item`, `send_message`, and a SQL query over sqlite in place of Athena). Pointing the workflow at real clients changes the constructor, not the stage code.
- `workflow.py` is the prototype loop and the production loop (3 attempts per report, idempotent `put_item`, SQS-style dead letters). `prices()` is list-price arithmetic with assumed rates, not a quote.
- `llm.py` calls the shared gateway; `check_brief` rejects any number not in the run result and any site not in the action list.
- Endpoints: `GET /health`, `GET /api/stages`, `POST /api/run {mode, model}`.
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: real AWS accounts or IAM, Bedrock, infrastructure-as-code, authentication, real report data.
