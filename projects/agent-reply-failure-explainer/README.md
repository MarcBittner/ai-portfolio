# agent-reply-failure-explainer

![Why didn't my agent answer this email?](docs/screenshot.png)

A developer building on an email API for agents writes in: "my agent didn't respond to this email." This page takes the message's delivery timeline (receive, authentication, policy, webhook, send) and returns the one stage that stopped it, the exact events that prove it, the fix, and the sentence support would send. A model can propose the diagnosis; code re-derives it from the events and rejects a wrong stage, an invented event or a stray address. With an empty timeline it refuses to guess. Sending is simulated.

**Live:** https://agent-reply-failure-explainer.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Webhook failing.** Press "Run it": the message was delivered, but the developer's endpoint returned 401 on all retries. The cited events are the first and last attempt.
2. **Spoofed sender.** DKIM failed, so the mail was quarantined before the inbox: the developer's agent was never at fault.
3. **Allow-list.** A new customer is not on the list. The fix is a settings change, not a code change.
4. **Suppressed recipient.** The agent did answer; the reply was dropped because of an earlier hard bounce.
5. **Auto-reply loop.** Loop protection paused the reply. The page explains it as protection, not a bug.
6. **No events.** Nothing about this message reached the service. The page declines to name a cause.
7. **Bad proposals.** Six wrong diagnoses (wrong stage, invented event, mismatched fix, address leak, partial evidence). Each is rejected with the reason.

## Why it is built this way

- The first question a developer asks is "where did it stop". The answer is a pipeline stage and the events that show it, not a paragraph.
- Blame goes to the earliest stage that stopped the message; later stages are only noise once an earlier one failed.
- A support answer must not leak another customer's address, so every address in the message is checked against the timeline.
- Silence is a result: with no events the problem is upstream and the page says so.

## Run it locally

```bash
cd projects/agent-reply-failure-explainer
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Pipeline stages** (`domain.py`): receive, auth, policy, webhook, send; each cause is a small rule over those events.
- **Verifier:** the cause, the deciding event ids, the fix id and the address check are all re-derived from the timeline.
- **Scope:** fictional timelines shaped like an inbound-mail pipeline; no real mail is read or sent.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
