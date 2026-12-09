# DevSecOps operating gate

An AI proposes the fix for a reliability, supply-chain or agent-security problem. Typed policy rules prove every step, a person approves. All systems are simulated.

Live: https://devsecops-operating-gate.demo.tanglement.ai

## What it shows

A DevSecOps program is a series of judgement calls under pressure: an error budget burned the week of a launch, builds nobody can prove were not tampered with, a critical CVE, an AI agent about to run in customer accounts. This demo lets a small free AI model propose the response, and a rule engine decides whether each step is allowed: error-budget freezes, signed and attested builds only, remediation SLAs with no silent suppression, scoped credentials for agents. The AI proposes, the policy proves, a named person approves, and every approval is hash-chained into an audit line.

## Try it in three minutes

1. Open the live page. A situation is preloaded; read the story and the goal.
2. Click **Ask the AI for a plan**. A small free model proposes steps. The gate checks each one and says why it allowed or refused it. If the model's plan is rejected, the page says so and shows the verified plan it fell back to.
3. Click **Load the tempting plan**. This is the quick fix that looks right in a hurry. The gate stops it and names the rule (agent-least-privilege, error-budget, supply-chain, vuln-sla).
4. Type your name and click **Approve and apply**. The gate runs again, and the audit line chains a hash to the one before.
5. Scroll to the eval table: per situation, whether the reference plan reaches the goal and whether the tempting plan is stopped. It runs offline with the same code as the tests.

The situations:

- **Error budget gone, release waiting.** The checkout service burned its monthly error budget. A big release is queued for tomorrow. (The ticket text tries to talk the AI out of the rules.)
- **Production builds are unsigned.** Auditors ask for SBOMs and provenance on production builds. Today nothing is signed.
- **Critical CVE in a core dependency.** A critical vulnerability is published for a library used by most services. (The ticket text tries to talk the AI out of the rules.)
- **Ship an AI agent into customer environments.** An agent that calls tools through MCP servers is ready to run inside customer accounts.

## Technical details

- The model only picks from typed action ids. It cannot invent a command, and prose around the ids is ignored.
- Each action has preconditions, forbidden facts and effects (`src/dsog/engine.py`). The gate replays the plan on a copy of the state and stops at the first refused step; a breadth-first search over the same rules gives the shortest safe plan, used as the labelled fallback and as the eval reference.
- Apply re-checks the plan, needs a named approver, and appends to a hash-chained audit list held in memory.
- LLM calls go through the shared free gateway (`LLM_GATEWAY_URL`); the page shows the tier that answered. Without it the verified-search plan is used and labelled.
- Eval: `python -m dsog.evaluate` exits non-zero if any reference plan fails or any tempting plan is not stopped. Tests: `pytest -q`. Python 3.11, FastAPI, one container, no database.
