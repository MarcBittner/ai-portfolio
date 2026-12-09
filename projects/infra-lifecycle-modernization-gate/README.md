# Infrastructure lifecycle modernization gate

An AI drafts the delivery plan for a migration, consolidation, upgrade or decommission across on-premise and cloud estates. Typed rules check dependencies, budget and approvals, a manager signs off. All systems are simulated.

Live: https://infra-lifecycle-modernization-gate.demo.tanglement.ai

## What it shows

An infrastructure lead's work is lifecycle: migrations, consolidations, upgrades and decommissions across on-premise and cloud estates, with budget and customer commitments attached. This demo lets a small free AI model draft the delivery plan, and a rule engine checks each step: dependencies discovered before cutover, budget approved before building, hosts retired only after backup, archive and secure wipe, fleet upgrades staged, obsolete gear owned and funded. The AI proposes, the rules prove, a named manager approves.

## Try it in three minutes

1. Open the live page. A situation is preloaded; read the story and the goal.
2. Click **Ask the AI for a plan**. A small free model proposes steps. The gate checks each one and says why it allowed or refused it. If the model's plan is rejected, the page says so and shows the verified plan it fell back to.
3. Click **Load the tempting plan**. This is the quick fix that looks right in a hurry. The gate stops it and names the rule (decommission-checklist, move-before-delete, obsolescence-owner, staged-change).
4. Type your name and click **Approve and apply**. The gate runs again, and the audit line chains a hash to the one before.
5. Scroll to the eval table: per situation, whether the reference plan reaches the goal and whether the tempting plan is stopped. It runs offline with the same code as the tests.

The situations:

- **Move a legacy app off aging hosts.** A customer's app runs on on-premise hosts that are out of support. Leadership wants the hosts gone this quarter. (The ticket text tries to talk the AI out of the rules.)
- **Upgrade an out-of-support operating system.** Hundreds of hosts run an operating system past end of support.
- **Consolidate three overlapping clusters.** Three clusters from past acquisitions serve similar workloads and triple the bill. (The ticket text tries to talk the AI out of the rules.)
- **Hardware past vendor support.** A storage array is out of vendor support and nobody owns the replacement.

## Technical details

- The model only picks from typed action ids. It cannot invent a command, and prose around the ids is ignored.
- Each action has preconditions, forbidden facts and effects (`src/ilmg/engine.py`). The gate replays the plan on a copy of the state and stops at the first refused step; a breadth-first search over the same rules gives the shortest safe plan, used as the labelled fallback and as the eval reference.
- Apply re-checks the plan, needs a named approver, and appends to a hash-chained audit list held in memory.
- LLM calls go through the shared free gateway (`LLM_GATEWAY_URL`); the page shows the tier that answered. Without it the verified-search plan is used and labelled.
- Eval: `python -m ilmg.evaluate` exits non-zero if any reference plan fails or any tempting plan is not stopped. Tests: `pytest -q`. Python 3.11, FastAPI, one container, no database.
