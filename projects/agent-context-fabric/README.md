# What may an AI agent read and do on company data?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-context-fabric.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small context layer for agents: it finds the tables a question needs, holds back columns the agent
may not see, pauses risky actions for a person, and scores every rule change before it is merged.

**Live demo: [agent-context-fabric.demo.tanglement.ai](https://agent-context-fabric.demo.tanglement.ai)**

All data is made up. No AI model is called: the planner and the policy are plain rules.

## Try it

Press **Take the guided tour**, or:

1. **Get context** as the fleet support agent, and read what was masked or removed.
2. **Agent: issue a credit** for 149.55, then **Approve**. It runs once.
3. Pick **keyword search only** and **Run the gate**: the change is blocked.
4. Add the phone column: it is classified as personal data and masked.

## What it does

| Part | What it does |
|---|---|
| Context retrieval | Adds intent words, ranks tables (BM25), follows joins, applies the agent's policy, packs to a token budget, shows the trace |
| Human in the loop | Writes wait for a person, run once, and are voided if rules or schema changed meanwhile |
| Release gate | Seven test questions: needed tables found, no held column shown, large credits still need a person |
| Declared settings | Merged revisions with a fingerprint; a hand edit is put back by Reconcile |
| Schema change | New columns are classified by name; unknown means restricted |
| `/mcp` | JSON-RPC `initialize`, `tools/list`, `tools/call`, limited to the agent's granted tools |

## Limits

- The agent name and the approver are taken as given; there is no sign-in.
- Data, settings and approvals live in memory, per visit.
- The test questions and the planner's word list were written for this catalog.
- `/mcp` covers the three methods above over plain HTTP, not the whole protocol.

## Run it

```
pip install -e ".[dev]"
pytest
uvicorn fabric.api:app --port 8080
```
