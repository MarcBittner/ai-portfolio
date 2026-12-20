# Support floor copilot

It is 10:00 and chat has just jumped by 60%. Email is quiet. Who should move over, what will it cost the queue they leave, and who gets to say yes?

This demo is a staffing agent for a customer support floor. It watches live volume, who is on shift and each queue's wait target, spots trouble before customers feel it, and then asks you or acts, within limits you set. The floor, the people and the numbers are invented.

**Live demo:** https://support-floor-copilot-demo.tanglement.ai

## Try it (about 3 minutes)

1. Keep **Chat surge after a product email** selected. The clock reads 10:00. Under *Waiting for you* the agent proposes moving Ravi from Email to Chat, with what it saw, why, and the worst wait before and after.
2. Click **Back 15 min**. At 09:45 it saw one odd interval and did nothing: *unconfirmed, held for one more interval*.
3. Go forward to 10:00 and click **Approve**. Step on a few intervals and watch the roster, the chart and *Customer wait above target* change, next to what would have happened with no agent.
4. Set **Moving agents** to **Auto** and step forward again. The agent now moves people itself when the queue it takes from stays well inside its own target, and the audit trail records it as the agent's act.
5. Pick **Two phone agents call in sick**. The contract needs three on phones. The agent will not take anyone out of phones, and says which moves it passed over and why.
6. Pick **The chat feed goes quiet while chat is surging** and move to 10:45. Chat is flagged *feed stale* and the agent refuses to act on it, because the numbers are old. The dashed bars are the real volume it could not see. Email shows a single 5x interval that did not repeat, treated as a glitch.
7. Click **Run the checks** at the bottom.

## Why it is built this way

- **Rules decide, nothing is guessed.** Each recommendation comes from a four-interval projection built from live volume against the forecast, so a reader can follow every number.
- **It knows when its data is bad.** A feed older than 30 minutes, or one interval far above forecast after a normal one, stops the agent from acting on that queue until someone has looked.
- **Customer policy is a hard limit.** The phone minimum, the daily limit on extra-time offers and a cooldown that stops it shuffling the same person are rules, not suggestions.
- **Autonomy is a dial per kind of action.** Moves can be off, ask, or auto. Anything that spends money always needs a person.
- **Every act is explainable afterwards.** The audit trail keeps the facts behind each action and who applied it.

## Technical details

Python 3.11, FastAPI, pydantic. A single static page with no build step.

| File | What it does |
|---|---|
| `src/support_floor_copilot/data.py` | Queues, targets, policy, forecast, roster and the three scripted situations (including the stale feed and glitch) |
| `src/support_floor_copilot/agent.py` | Observation and data-quality checks, four-interval projection, donor selection with policy and cooldown, autonomy, replay and audit log |
| `src/support_floor_copilot/api.py` | `/api/state`, `/api/scenarios`, `/api/checks`, `/health` |
| `src/support_floor_copilot/static/index.html` | The single-page UI |

The server is stateless. The browser sends the situation, the interval, the autonomy settings and the answers given so far, and the server replays the shift from 08:00 deterministically, so the same inputs always give the same trail. Unanswered requests expire at the next interval.

Run it: `pip install -e .[dev] && uvicorn support_floor_copilot.api:app` and `pytest`.
