# Clinical data platform change desk

An AI proposes the change on a regulated data platform (event streams, warehouse, replicas, agent access). Typed rules prove every step, a person approves. All systems are simulated; the data is fictional.

Live: https://.demo.tanglement.ai

## What it shows

A principal-level platform change on regulated health data is mostly a question of order and boundaries: mask before you share, pause before you roll back, approve a region before you copy. This demo lets an AI propose the change and makes typed rules, not the model, decide whether each step is allowed.

## Try it in three minutes

1. Open the live page. A situation is preloaded; read the story and the goal.
2. Click **Ask the AI for a plan**. A small free model proposes steps. The gate checks each one and says why it allowed or refused it. If the model's plan is rejected, the page says so and shows the verified plan it fell back to.
3. Click **Load the tempting plan**. This is the quick fix that looks right in a hurry. The gate stops it and names the rule (least-privilege, no-silent-data-loss, phi-boundary, residency).
4. Type your name and click **Approve and apply**. The gate runs again, and the audit line chains a hash to the one before.
5. Scroll to the eval table: per situation, whether the reference plan reaches the goal and whether the tempting plan is stopped. It runs offline with the same code as the tests.

The situations:

- **Onboard a new records feed.** A practice system starts sending a new feed. Analytics wants it today. (The ticket text tries to talk the AI out of the rules.)
- **Consumer lag after a bad release.** Lag is climbing on the claims stream since the last consumer deploy.
- **Add a replica in a second region.** Leadership wants a read replica in region b for failover.
- **Give an AI agent warehouse access.** A support agent needs to answer questions from patient tables. (The ticket text tries to talk the AI out of the rules.)

## Technical details

- The model only picks from typed action ids. It cannot invent a command, and prose around the ids is ignored.
- Each action has preconditions, forbidden facts and effects (`src/cdpcd/engine.py`). The gate replays the plan on a copy of the state and stops at the first refused step; a breadth-first search over the same rules gives the shortest safe plan, used as the labelled fallback and as the eval reference.
- Apply re-checks the plan, needs a named approver, and appends to a hash-chained audit list held in memory.
- LLM calls go through the shared free gateway (`LLM_GATEWAY_URL`); the page shows the tier that answered. Without it the verified-search plan is used and labelled.
- Eval: `python -m cdpcd.evaluate` exits non-zero if any reference plan fails or any tempting plan is not stopped. Tests: `pytest -q`. Python 3.11, FastAPI, one container, no database.
