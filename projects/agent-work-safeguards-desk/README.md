# Agent work safeguards desk

People direct AI agents; the platform decides whether agent work may reach customers. An AI proposes the route, typed safeguards prove every step, a named owner approves. Everything is simulated.

Live: https://.demo.tanglement.ai

## What it shows

The hard part of an agent-first company is not getting agents to write code, it is the safeguards that let their work reach customers without lowering quality or trust: a named owner, checks, a canary, a token cap, a scoped identity. This demo lets an AI propose the route and makes typed rules decide each step.

## Try it in three minutes

1. Open the live page. A situation is preloaded; read the story and the goal.
2. Click **Ask the AI for a plan**. A small free model proposes steps. The gate checks each one and says why it allowed or refused it. If the model's plan is rejected, the page says so and shows the verified plan it fell back to.
3. Click **Load the tempting plan**. This is the quick fix that looks right in a hurry. The gate stops it and names the rule (agent-identity, blast-radius, earn-adoption, owner-and-checks).
4. Type your name and click **Approve and apply**. The gate runs again, and the audit line chains a hash to the one before.
5. Scroll to the eval table: per situation, whether the reference plan reaches the goal and whether the tempting plan is stopped. It runs offline with the same code as the tests.

The situations:

- **An agent's change is ready.** An agent opened a change to the billing page. Customers should get it safely today. (The ticket text tries to talk the AI out of the rules.)
- **An agent is burning tokens.** One agent run has looped for an hour and spend is climbing. Other agents are working.
- **An internal tool nobody uses yet.** Support asked for an internal tool. Leadership wants every team on it next week.
- **An agent needs production data.** A support agent needs to read order records to answer questions. (The ticket text tries to talk the AI out of the rules.)

## Technical details

- The model only picks from typed action ids. It cannot invent a command, and prose around the ids is ignored.
- Each action has preconditions, forbidden facts and effects (`src/awsd/engine.py`). The gate replays the plan on a copy of the state and stops at the first refused step; a breadth-first search over the same rules gives the shortest safe plan, used as the labelled fallback and as the eval reference.
- Apply re-checks the plan, needs a named approver, and appends to a hash-chained audit list held in memory.
- LLM calls go through the shared free gateway (`LLM_GATEWAY_URL`); the page shows the tier that answered. Without it the verified-search plan is used and labelled.
- Eval: `python -m awsd.evaluate` exits non-zero if any reference plan fails or any tempting plan is not stopped. Tests: `pytest -q`. Python 3.11, FastAPI, one container, no database.
