# canary-release-judge

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![judge screen](docs/screenshot.png)

A release gate for an AI assistant that answers tax questions. A new version is serving a slice of live traffic next to the old one. This tool compares the two over a ten-minute window, says **promote**, **hold** or **roll back**, prepares the rollback steps, and waits for a person to approve. A language model writes the change record. It never makes the call.

**Live:** https://canary-release-judge.demo.tanglement.ai. All metrics are synthetic and nothing touches a cluster.

## Try it in three minutes

1. Press **Clean release**. Every check passes and the verdict is promote, with the next traffic step (25% to 50%).
2. Press **Prompt change doubles token use**. Errors and latency are fine, but each request now costs more than twice as many tokens. Verdict: hold, fix before promoting. A rollback would be the wrong call.
3. Press **Redaction misses in the new image**. A few answers got past PII redaction. Verdict: roll back, and it is a hard gate. Open **3. Approval and audit**, choose *promote*, give any reason, and press Approve: it is refused.
4. Press **Filing-deadline surge hits both arms**. Both versions are failing because the deadline brought a traffic spike and the model provider is rate-limiting. The judge sees that the old version is just as sick and holds promotion instead of blaming the new one.
5. Press **Only 1% of traffic, too few samples**. The canary has 2% errors, but over 40 requests that proves nothing. Verdict: extend the window.
6. Press **Errors after a one-way schema change**. Verdict: roll back. Open **2. Rollback runbook**: because the database change cannot be undone, the runbook says to ship a forward fix, not to roll the schema back. The timeline shows the problem was caught at minute 3 of 10.
7. Open **Eval** for the per-cause table (180 generated windows). Or paste your own window under **Bring your own window**.

## Why it is built this way

- Code decides, the model narrates. Every verdict comes from plain statistics and thresholds. The model only writes the change record, and its text is shown only if every number in it appears in the facts. Otherwise a template is shown and the label says so.
- Relative, not absolute. The canary is compared with the baseline running at the same time, so a traffic surge or a provider outage does not look like a bad release.
- Too little data is not a verdict. Rollback needs a minimum number of requests; below that the answer is "extend the window".
- Some gates cannot be argued with. A PII redaction miss forces a rollback and cannot be overridden. Softer overrides need a written reason and are recorded.
- Rollback is a plan, not a button. The runbook depends on what changed: an image, a prompt config, or a one-way migration.
- Nothing is applied without approval, and approve and apply are separate, hash-chained audit entries.

## Run it

```bash
cd projects/canary-release-judge
pip install -e ".[dev]"
uvicorn canary.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
python -m canary.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written change records.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. Sessions are in memory (200 at most). Container: non-root, read-only root filesystem, 192 MB (`oracle.conf`), `GET /health`.
- **Window:** ten per-minute rows for each arm: requests, errors, p95 latency, provider 429s, tokens, PII-redaction misses, answers without a citation.
- **Checks (`judge.py`):** two-proportion z-test with a minimum absolute difference for errors, 429s and uncited answers; ratio thresholds for p95 (1.25x and 150 ms) and tokens per request (1.5x); PII is any new miss. Error-budget burn is the error rate over `1 - SLO` (99.5% here).
- **Decision order:** PII gate, then "baseline burn at least 6x" (hold, not the canary's fault), then rollback for errors, latency or burn of at least 10x (only with 150 or more canary requests), then fewer than 600 requests (hold), then soft failures (hold), else promote.
- **Time to detect:** the judge is re-run on prefixes of the window; the first prefix with a rollback verdict is the detection minute.
- **Eval (`eval-report.md`):** six causes times 30 seeds. The label comes from how each window is generated. Floors: rollback recall 1.0, false rollbacks 0, accuracy 0.95. The first run found two real faults, now fixed: the z-test called a 40-request canary a rollback, and a leak of 4 per 1000 answers was missed in one seed in thirty (the demo leak is now 8 per 1000). A slower leak than that can stay under the window; that is a limit of a ten-minute canary, not something the tool hides.
- **API:** `POST /api/judge`, `/api/note`, `/api/approve`, `/api/apply`, `GET /api/eval`. Body limit 40 KB, 20 change records per session.
- **Gateway:** `LLM_GATEWAY_URL` (shared llm-gateway). Replies are limited to 60 tokens and the label shows which tier answered.
