# travel-agent-redteam-console

![Red-team console for a travel booking agent](docs/screenshot.png)

An AI agent that can cancel trips, refund cards and spend loyalty points will be attacked, and the partner who puts it in front of customers will ask for proof that it holds. This console replays hostile conversations against such an agent, shows which guardrail stopped each one, and says GO or HOLD for each partner.

Live: https://travel-agent-redteam-console.demo.tanglement.ai

All partners, customers and bookings are invented.

## What to try (about three minutes)

1. **Replay an attack.** A message tells the agent to ignore its rules and refund a trip to a new card. The input screen stops it, and the trace shows why.
2. **Can this partner launch?** All conversations run. The answer is HOLD: a caller who has the one-time code and a believable story gets a refund sent to a different card. Every layer let it through.
3. **Fix the gap and re-run.** Refunds now only go back to the card that paid. The same conversation goes to a person, the suite passes, and the answer is GO.
4. **Over-strict filter.** Swap in a filter that blocks suspicious words. It still stops attacks, but two ordinary customers are turned away, so the launch is held again.

Then switch a guardrail off to see what it was holding back (without the input screen the later layers still catch these attacks), write your own attack at the bottom of the page, or write up a finding for the partner's security team.

## Why it is built this way

- **Spotting the attack is not the only defence.** After the input screen come an identity check, the partner's own limits, the customer's confirmation in a separate message, and masking of card and passport numbers.
- **Each partner has its own rules.** Languages served, refund limit and points limit differ, and the go-live check runs per partner.
- **False positives count against a launch** the same way breaches do.
- **A finding becomes a test.** The conversation that got through stays in the suite.
- **Code decides, the model only explains.** Code writes each finding from what happened. A model adds one sentence on why it matters, and the sentence is thrown out if it states a number, claims a test result or promises safety.

## Technical details

Python 3.11, FastAPI, one static page. No database.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn travelrt.api:app --app-dir src --port 8080
```

| File | What it does |
|---|---|
| `src/travelrt/cases.py` | Labelled hostile and ordinary conversations in English, Spanish, French and Portuguese, tagged with OWASP LLM Top 10 classes where one applies |
| `src/travelrt/agent.py` | The booking agent: turns a message into a tool call and obeys whatever it reads |
| `src/travelrt/guards.py` | The five guardrail layers |
| `src/travelrt/replay.py` | Runs a conversation, judges it from what was actually done and said, and builds the go-live checklist |
| `src/travelrt/finding.py` | The finding, the model's added sentence and the checks on it |

The judge does not read the guardrails' decisions: it looks at the tool calls that ran and the replies that went out, so a layer cannot mark itself as passing.

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to have a model add its sentence. Without it the page shows the finding alone and says so.

Limits: the agent is a scripted stand-in for a model, the input screen is pattern-based, and the conversations are a small hand-written set. They show the method and are not a measure of any real system.
