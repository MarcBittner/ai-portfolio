# From a production alarm to a checked, approved change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinic-notes-factory-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A small team that runs the cloud base of a clinic-notes product wants agents to triage alarms
and propose changes without letting a bad change through. This desk shows the loop, its limits,
its rules, the person's decision, the canary, and the quarter's plan that follows from a few weights.

**Live demo: [clinic-notes-factory-desk.demo.tanglement.ai](https://clinic-notes-factory-desk.demo.tanglement.ai)**

The product, data, traffic and prices are made up. No language model runs: written steps stand in
the model's place. Nothing is deployed, no cloud account exists and no `terraform` program runs.

## Try it

1. Pick **Raise the worker ceiling from 4 to 10** and press **Run the loop**. It stops at a person after ten tool calls; open any step for the raw JSON-RPC.
2. Run **Raise the alarm threshold**: the older tests pass, and two rules stop it.
3. Run **let workers fetch audio by plain link**: the public access rule stops it.
4. Run **Ship worker release 42**, type a name, press **Approve and start the canary**. The error share rises and traffic goes back.
5. Under the quarter's plan, move the weights and the team size and press **Make the plan**.
6. Download the evidence file.

## What is in it

- A tool server that speaks the Model Context Protocol: `initialize`, `tools/list`, `tools/call`, also on `POST /mcp`.
- A step limit and a spending limit, checked before each call.
- A parser for the subset of Terraform in [`infra/main.tf`](infra/main.tf), and a plan made by comparing two parsed configurations.
- Seven written rules, each with its reason; six are mapped to HIPAA Security Rule or SOC2 criteria and linked. A mapping, not a certification.
- A canary over made-up traffic with a written rollback rule; the rollback does not wait on the loop's limits.
- A quarter planner that picks the highest-scoring set that fits the team's weeks.

## Run it

```
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn factory.api:app --port 8080
```
