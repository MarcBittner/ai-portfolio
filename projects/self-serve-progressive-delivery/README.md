# self-serve-progressive-delivery

![release desk](docs/screenshot.png)

An engineer, or an AI agent working for one, wants to release a change to a data analytics platform: the workflow designer, the scheduled-run workers, the ODBC connectors to third-party databases, and the developer insights service. This is the self-service path that lets them do it without waiting on the platform team, and without being able to hurt much. GitLab CI runs the checks and hands the image to Argo Rollouts; Kargo promotes the freight to production only after the rollout analysis passes.

**Live:** https://self-serve-progressive-delivery.demo.tanglement.ai. All services and metrics are synthetic; nothing touches a cluster.

A variant of [self-serve-ship-rollback](../self-serve-ship-rollback), rebuilt around an analytics platform's services and a GitLab, Argo Rollouts and Kargo pipeline.

## Try it in three minutes

1. **C-101**, a Designer screen change. Press **Ship it**. Checks pass, traffic moves 5%, 25%, 50%, 100%, nobody was asked.
2. **C-103**, an agent's compute cost estimate. Press **Ship it**. Errors jump on the first 5% and it is rolled back on its own. Press **Ask the model what happened**.
3. **C-104**, an in-memory cache of ODBC driver metadata. It looks fine at 5%, then containers run out of memory at 25% and it is rolled back.
4. **C-102**, a column rename. A check blocks it because old and new code run side by side during a rollout, so a rename cannot be rolled back safely. Press **Apply the suggested fix** (add, write both, backfill, drop later), then ship.
5. **C-105**, automatic retries of scheduled runs. Blocked because a retry could write a customer's output table twice. Fix it and it still needs a person, because it asks to write to customer tables.
6. **C-106**, an agent asking the insights service to read every project's pipeline history. Press **Approve** with the agent's name: refused. Type your own name, then ship.
7. **C-107**, a driver manager upgrade while a customer database is down. Old and new versions fail alike, so the release is paused instead of blamed and rolled back.

Each change shows the GitLab CI job, the Argo Rollouts canary steps and the Kargo stage that would carry it.

## Why this fits a Staff Developer Platform Engineer role

- **Progressive delivery with auto-promote and auto-rollback**: canary steps with analysis between them, rollback without a human when the new version is worse than the old one, Kargo promotion only on a passing analysis.
- **Roll back or roll forward**: a failure on both arms pauses instead of rolling back; a non-reversible schema change is blocked until it is split into an expand and contract.
- **Safe database change** for production systems, checked before anything ships.
- **Connector DevOps**: the ODBC gateway goes through the same path as every other service.
- **AI SDLC**: agents use the same release path as engineers, with one limit: they cannot approve new access for themselves.
- **Adoption**: every failed check says what to do, so the fix does not become a ticket to the platform team.

## Why it is built this way

- **Self-service is the default.** Most changes need no approval. A person is asked only when a change wants new access, so the question is rare enough to be read.
- **Checks explain themselves.** Every failed check says what to do.
- **Compare with the old version, not a fixed line.** If both are failing, rolling back would not help.
- **Code decides, the model explains.** The model's explanation is shown only if it is backed by the log lines; otherwise a rule-written one is shown and labelled.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory per browser session.
- `engine.py`: six deploy checks, the approval rule, and the rollout. Limits per step: error rate more than 1 point above the old version, p95 latency more than 1.3 times, or more than 2 restarts.
- The GitLab CI, Argo Rollouts and Kargo YAML shown in the app is generated to show how the same rules would be wired; it is not applied anywhere.
- `llm.py` calls a shared gateway (`LLM_GATEWAY_URL`). With no gateway the app works fully and says the text is rule-written.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn shipdesk.api:app --port 8080
```
