# self-serve-ship-rollback

![release desk](docs/screenshot.png)

An engineer, or an AI agent working for one, wants to release a change to a platform that handles returns, exchanges and refunds. This is the path that lets them do it without waiting on anyone, and without being able to hurt much.

**Live:** https://self-serve-ship-rollback.demo.tanglement.ai. All services and metrics are synthetic; nothing touches a cluster.

## Try it in three minutes

1. **C-101**, a screen change. Press **Ship it**. Checks pass, traffic moves 5%, 25%, 50%, 100%, nobody was asked.
2. **C-103**, an agent's store-credit bonus. Press **Ship it**. Errors jump on the first 5% and it is rolled back on its own. Press **Ask the model what happened**.
3. **C-104**, an in-memory cache. It looks fine at 5%, then containers run out of memory at 25% and it is rolled back.
4. **C-102**, a column rename. A check blocks it because old and new code run side by side during a release. Press **Apply the suggested fix**, then ship.
5. **C-105**, automatic refund retries. Blocked because a retry could pay a customer twice. Fix it and it still needs a person, because it asks to issue refunds.
6. **C-106**, an agent asking to read order history. Press **Approve** with the agent's name: refused. Type your own name, then ship.
7. **C-107**, a library upgrade during a carrier outage. Old and new versions fail alike, so the release is paused instead of blamed.

## Why it is built this way

- **Self-service is the default.** Most changes need no approval. A person is asked only when a change wants new access, so the question is rare enough to be read.
- **Checks explain themselves.** Every failed check says what to do, so the fix does not become a ticket to the platform team.
- **Compare with the old version, not a fixed line.** If both are failing, rolling back would not help.
- **Agents get the same path with one limit.** They can ship; they cannot grant themselves access.
- **Code decides, the model explains.** The model's explanation is shown only if it is backed by the log lines; otherwise a rule-written one is shown and labelled.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory per browser session.
- `engine.py`: six deploy checks, the approval rule, and the rollout. Limits per step: error rate more than 1 point above the old version, p95 latency more than 1.3 times, or more than 2 restarts.
- The GitLab CI and Argo Rollouts YAML shown in the app is generated as an illustration of how the same rules would be wired; it is not applied anywhere.
- `llm.py` calls a shared gateway (`LLM_GATEWAY_URL`). With no gateway the app works fully and says the text is rule-written.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn shipdesk.api:app --port 8080
```
