# Agent governance roadmap desk

A working model of how a product manager runs an agent governance product: which customer asks come first, what each one is measured by, which integrations to build, and what the control that enforces a policy actually looks like.

Live demo: https://agent-governance-roadmap-desk-demo.tanglement.ai

Customers want to know which agents they have, set a rule for each, make the rule hold where the agent runs, and prove it to an auditor. Everything here is synthetic.

## Try it (about 3 minutes)

1. **Roadmap.** Eight design-partner asks are ranked from four weights: customer demand, revenue at stake, impact on the product measure, and ease. Move a slider and the order and the Jan to Jun plan change. Lower "Weeks per month" and the large items fall out into "Deferred".
2. Press **+1 partner asked** on the MCP approval list. Customer feedback moves it up the list and into an earlier month.
3. **Success measures.** Each ask is tied to one measure with a baseline and a target. The size of the gap feeds the ask's impact score.
4. **Integrations.** Coding agents, MCP servers, identity, device management and cloud logs ranked by value unlocked per engineer-week. Integrations that can only report, not block, are marked.
5. **Policy to control.** Pick a policy and an integration. The desk produces the control, where it is enforced, and the evidence it writes. Choose an integration that cannot provide the control and it says so and names one that can. Then run agent calls: three are denied for a different policy each (tool not allowed, scope outside the declaration, no owner), and every call lands in the audit record.

## Why it is built this way

- **Priority is arithmetic you can see.** Weights, scores and capacity are plain code with tests; changing a weight changes the plan for a stated reason.
- **A policy is only done when something enforces it.** The translator refuses to claim a control from an integration that cannot provide it.
- **Reporting is not enforcing.** Integrations are marked by whether they can block an action where the agent runs.

What it does not do: discover real agents, connect to an identity provider, or store anything beyond the session's counters.

## Technical details

Python 3.11, FastAPI, a single static page. `src/agrd/core.py` holds scoring, capacity planning, integration ranking, the policy translator and the runtime check; `data.py` the synthetic asks. Run `pip install -e .[dev] && pytest` from this folder, `uvicorn agrd.api:app` to serve.
