# support-agent-ops-desk

A member-support AI agent answers chat, voice and email. Someone has to own it: how well it does by channel, whether each change to it may ship, and which human-driven dispute work can move to automation. This desk puts those three jobs on one page.

**Live:** https://support-agent-ops-desk.demo.tanglement.ai · all data is generated and fictional; approvals are simulated.

## Try this (about three minutes)

1. **Agent by channel.** Read containment and satisfaction for chat, voice and email. Contacts the agent must hand to a person (bankruptcy, fraud, hardship) are not counted against it. Then read which journeys cost the most when handed off, and the target range with its assumptions.
2. **Change gate.** Run each of four changes. A prompt update is promoted one rung; a voice tool that raised containment is rolled back because two hardship callers never reached a person; 90 replays are too few, so hold; a flow that drops satisfaction under the floor is rolled back. Press "Ask the model first", then try the three wrong proposals.
3. **Dispute automation.** Route five disputes. A card dispute with evidence is automated up to the money step and waits for a person's approval; a bankruptcy match is person-only; a missing-evidence case asks the member now because the clock is running; an unknown pattern goes to engineering. The value table shows assumed time saved per workflow.

## Why it is built this way

- Releases, rollbacks and routes are rules, so code owns them. A model may propose; a proposal that disagrees with the rules is rejected with the reason.
- Containment counts only what the agent should resolve. Pushing it up by hiding handoffs is the failure this guards against.
- Money movement and case closure keep a person in the loop; "fully automate" is never an allowed route.

## Run it locally

```bash
cd projects/support-agent-ops-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn opsdesk.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else works without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 128 MB container, `GET /health`, `$PORT`.
- **Data:** 1,800 generated contacts (seeded), four replayed agent changes, five disputes; defined in `domain.py`.
- **Gate:** must-hand-off misses 0; satisfaction at least 4.2; containment no more than 2 points under baseline; tool errors under 1.5%; at least 200 replays; canary ladder 5/25/100.
- **Routes:** `automate_with_approval`, `person_only`, `request_evidence`, `engineering`; Reg E 10-day and FCRA 30-day clocks.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the offline tier counts as no answer and the page says so.
- **API:** `GET /health`, `/api/scorecard`, `/api/changes`, `/api/disputes`, `/api/value`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`.
- **Limits:** the timings behind the value table are assumptions, not measurements; restart clears the audit list.
