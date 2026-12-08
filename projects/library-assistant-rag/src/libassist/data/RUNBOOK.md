# Production-support runbook

Service: one container, one process, in-memory state, port from `$PORT`.

## Health
- `GET /health` returns `{"status":"ok"}`. If it does not, the process is down: restart the container (`docker restart <name>` or `podman restart <name>`). State (audit log, overrides) resets; nothing else is lost.
- `GET /api/ops` shows counters and whether the model gateway is configured.

## Symptoms
| Symptom | Likely cause | Check | Action |
|---|---|---|---|
| Answers say "extractive" although "Use the model" is on | gateway unreachable, rate limited or timed out | `model_errors` counter in `/api/ops`; the answer card shows the error | Nothing to fix: the assistant degrades to the extractive answer on purpose. Check the gateway's own health, raise `LLM_TIMEOUT` if it is only slow |
| Tier label says "small CPU model" or "offline" | the gateway ran out of free upstream quota | label on the card | Expected. Answers stay verified. Wait for the quota reset |
| `verifier_overrides` climbing | the model cites passages it was not given or states numbers that are not in the sources | the "Verification" panel on the card | Working as designed. If the rate stays above 20 percent, shorten the passages or change the model |
| Many "no_kb_answer" escalations | knowledge-base gap | Staff dataset tab, "Knowledge-base gaps" | Add or edit an article in `data/kb.txt`, run the eval, redeploy |
| Eval gate fails after a change | retrieval regression | `python -m libassist.evaluate` lists the missed case ids | Fix the article or the synonym list; the gate must pass before release |

## Operate
- Run: `docker run -p 8080:8080 -e PORT=8080 library-assistant-rag` (Podman: same flags, `podman run`).
- Environment: `LLM_GATEWAY_URL` (optional), `LLM_TIMEOUT` seconds (default 40).
- Logs: uvicorn access log on stdout; `docker logs <name>`.
- Release check: `python -m libassist.evaluate` must print `gate PASS` and the same digest as the previous release unless the knowledge base changed.
