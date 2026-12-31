# Care Agent Rollout Planner

A clinic group wants AI agents. This app takes the discovery notes (processes, volumes, systems, signed agreements),
says which work an agent may take on first and why, drafts the one-page proposal, and then checks a week of agent
answers against the record before any saved hours are reported.

**Live demo: [care-agent-rollout-planner.demo.tanglement.ai](https://care-agent-rollout-planner.demo.tanglement.ai)**

All data is made up. No model is called: the rules are ordinary code you can read in `src/carerollout/engine.py`.
It does not decide what is legal; a signed agreement is an input, not a finding.

## The rules

- Patient data in a system without a signed business associate agreement blocks the process.
- Under 20 hours a month, after checking time, is not worth building.
- A system with no API, or a record change nobody checks, waits for the second wave.
- Payback counts only the first wave.
- A trial under the agreed accuracy stops. One that meets it but marks an uncovered patient as covered is held.

## Run it

```bash
pip install -e '.[dev]' && pytest
cd web && npm ci && npm run build && cd ..
PYTHONPATH=src uvicorn carerollout.main:app --port 8080
```

Python 3.11, FastAPI, TypeScript, React.
