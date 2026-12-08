# process-to-bpmn-improvement-loop

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Describe a business process in plain English and get an executable BPMN 2.0 workflow. Then watch the loop that keeps it improving: mine the production log, propose changes with evidence, let a person approve each one, and measure the gain by replay.

**Live:** https://process-to-bpmn-improvement-loop.demo.tanglement.ai (synthetic data only).

## Try this (about 3 minutes)

1. Open the page. "Insurance claim intake" is preloaded. Press **Generate BPMN**. The diagram appears with people, systems and an AI step told apart, plus eight checks run on the generated XML (reachable, no dead ends, every decision has a default branch, every human task has an owner, every automated task has retries). Press **Download .bpmn** to open it in Camunda Modeler.
2. Tick "Let the model classify the steps" and generate again. The page says which steps the model labelled and which the rules did. If the model is busy or offline the page says that too.
3. Go to **Improve from the log** and press **Load and mine the log**. A simulated production log (600 cases) is mined. Each proposal shows its evidence and its stated assumption: escalate a step that waits too long, auto-approve small amounts that people always approve, check completeness where submissions keep coming back.
4. **Approve** one. The diagram changes, the checks run again, the audit trail records who decided what, and the replay shows the measured gain. Reject another and nothing changes.
5. Switch the sample to "Expense reimbursement". Nothing is wrong with it, and the miner proposes nothing. That is the control.
6. Open **Eval and gate** and run it. Then press "Break the parser, run again": the gate fails and names the check.

## Why it is built this way

A generated workflow is only useful if someone can trust it in production. So the model has one narrow job (label each step as a person, a system or an AI agent, and write the plain-language explanations). Code does the rest: the BPMN structure, the checks, the log mining, the numbers in every proposal, the change itself and the replay. A person decides every change, and every decision is logged.

Gains come from replaying the changed process on a seed the miner never saw. Where a gain depends on a guess (for example "late work is picked up faster after an alert") the guess is printed under the proposal.

## Run locally

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn procloop.api:app --port 8080
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai   # optional: model labelling and wording
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, standard-library XML and SVG, a small static page. The output is BPMN 2.0 with Zeebe extensions (`zeebe:taskDefinition` with retries, `zeebe:assignmentDefinition`, FEEL conditions such as `= amount > 5000`) and diagram interchange, so it opens in Camunda Modeler. It has not been deployed to a Camunda cluster here.
- **Parsing:** one sentence per step; "If X, A; otherwise B" becomes an exclusive gateway with a default flow. `ir.classify` is rule based. With the model switched on, `llm.classify_steps` asks for `number|kind|name` lines and drops any line that does not validate; rules fill the gaps. Structure never comes from the model.
- **Log and miner:** `sim.simulate` is a seeded simulator whose hidden timings and approval behaviour stand in for production. `sim.mine` sees only the events: per-step waits, share of cycle time, redo rate, approval rate, and the largest amount up to which approvals stay at 97% or better (1000 grid, at least 30 decisions).
- **Proposals:** `improve.propose` applies fixed thresholds (wait at least 120 min and 15% of cycle; redo rate at least 10%). `improve.apply` rewrites the block tree; the BPMN is regenerated and linted again.
- **Replay:** 600 cases on seed 9001 with mined timings, before and after. Totals use `math.fsum`.
- **Eval:** `GET /api/eval` (`?degrade=true` breaks the parser). Gate: every step kind recalled at 90% or better, step counts exact, every planted problem found, zero proposals on the control, all BPMN lint passes, at least 15% mean cycle gain on the problem processes. The labelled steps are a development set (the rules were written against them), and one step in it is still misclassified.
- **Limits:** sessions are in memory (200 kept); custom text can be generated and linted but has no production log; the gateway's fallback model is small, so model wording is short and labelled.
- **Deploy:** Dockerfile, `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
