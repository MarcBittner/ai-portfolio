# campaign-send-plan-gate

An AI agent can draft a campaign in a minute; what makes email reach inboxes is how much goes out, when, and from which domain. This page takes the facts of one campaign (audience, suppressed addresses, how old the sending domain is, the last week's complaint and bounce rates, the email provider's hourly limit) and produces a send plan: send or pause, how many today, how many days it takes. A model proposes the plan; code re-derives every number and rejects a plan that sends through a reputation problem, ignores warm-up, counts suppressed addresses or exceeds the provider limit. Sending is simulated.

**Live:** https://campaign-send-plan-gate.demo.tanglement.ai · all brands and numbers are made up.

## Try this (about three minutes)

1. **A healthy brand, mature domain.** Press "Run it": 3,000 suppressed addresses come out, 117,000 go today, done in one day. Press "Start sending (simulated)".
2. **A new sending domain.** Day 5 of warm-up: 2,000 a day, 15 days to finish. The cap, not the audience, sets the pace.
3. **Complaints went up.** 0.45% is over the limit: pause, with the follow-up to investigate by list source.
4. **A big audience, a slow provider tier.** 900,000 subscribers but the provider allows 160,000 in the send window: six days.
5. **Complaints exactly at the line.** The rule says "over", so this one goes.
6. **Bad plans.** Five wrong plans (send through complaints, ignore warm-up, count suppressed addresses, exceed the provider limit, treat the limit as exclusive). Each is rejected with the reason.

## Why it is built this way

- High-volume sending fails slowly and then all at once: reputation damage shows up days later. The plan has to be checked before the first message goes out.
- The model is good at drafting and poor at arithmetic over four limits. The numbers are recomputed.
- A pause names the next action, so a stopped campaign leaves a to-do list rather than a silent queue.

## Run it locally

```bash
cd projects/campaign-send-plan-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): eligible = audience minus suppressed; daily cap by domain age; provider limit times an 8-hour window; pause when complaints exceed 0.30% or bounces exceed 5.00% (limits are inclusive); days = ceil(eligible / today).
- **Verifier:** the action, today's volume and the days to finish equal the recomputed values.
- **Shared model:** the plan comes from the shared gateway; the UI labels the tier that answered, and falls back to the computed plan when the reply is unusable.
