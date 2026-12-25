# Security program board with a human approval gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-agent-gated-program-board-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small security team can let software agents do the first pass on findings, but someone has
to decide what gets changed and whether the agents are any good. This board rates and routes
a queue of findings, waits for an approval on each one, and counts how often the first pass was wrong.

**Live demo: [security-agent-gated-program-board-demo.tanglement.ai](https://security-agent-gated-program-board-demo.tanglement.ai)**

The findings, agents, risks and budget are invented. The agents are simulated by fixed rules.

![The findings queue after the first pass, with approve, reject and force merge buttons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-agent-gated-program-board/docs/main.webp)

## Try it

1. Press **Run security agents**. Ten findings get a verdict, a severity, an owner and a proposed change.
2. Press **Force merge** on the first row. A message says no approval is recorded and the merge gate refuses.
3. Press **Approve** on a critical finding. Its state becomes merged and **Median time to remediate** shows a figure.
4. Press **Reject** on another. It stays in the queue as rejected and still counts as open if it is high risk.
5. Read **Agent misses**: one of three dismissals was a real problem. Press **Reset** to start over.

## What it does

| Part | What it shows |
|---|---|
| Measures | Triaged, awaiting approval, merged, open high risk, triage time, agent misses, time to remediate |
| Findings queue | Verdict, severity and fix deadline in hours, owning team, proposed change, state |
| Who owns what | The five teams and what each one covers |
| Agents are identities | Four agents, their access, and whether they can write |
| Risk posture and tooling budget | Four risks with treatment, and the total tool budget in dollars and the items in it |

## Why it is built this way

- **A merge needs an approval.** The only path to a merged state is the decision call on a finding that is waiting for one. The force merge call answers with an error. The limit: there is no sign-in, so anyone who can reach the server can approve.
- **Each finding gets one decision.** A second approve or reject on the same finding is refused with a conflict. The limit: **Reset** clears all decisions.
- **A wrong dismissal is counted.** Each sample finding carries a flag, not shown on the page, for whether it is real, and the board compares the verdict with it. The limit: a live queue has no such flag, so someone would have to label misses.
- **The same input gives the same result.** Verdict, severity, owner and deadline come from short rules in code, not from a model. The limit: the severity rule also reads the hidden real flag, so it is better informed than a real first pass would be.

![The measures after a decision, including agent misses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-agent-gated-program-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  A --> E[Board rules in memory]
  D[Sample findings, agents, risks, budget] --> E
  E --> M[Measures]
  M --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Page | One static HTML file |
| State | In memory |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-agent-gated-program-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn secboard.api:app --app-dir src --port 8000
```

Then open http://localhost:8000 in a browser.

## Technical details

- **API routes:** `GET /health`, `GET /api/state`, `POST /api/triage`, `POST /api/findings/{fid}/decision`, `POST /api/findings/{fid}/merge`, `POST /api/reset`.
- **Gate answers:** the force merge call returns 403 for a finding that is not merged, 409 for one that already is, and 404 for an unknown id.
- **Verdict rule:** a finding with no exploit path is called a false positive unless it involves patient data or comes from the endpoint report.
- **Fixed figures:** the agent and manual triage times (2 and 25 minutes) are constants. Time to remediate is made up from the order of approvals. Neither is measured.
- **Proposals:** proposed changes are fixed text, either from the sample data or one standard line for a dismissal. No merge request is opened and no code is changed.
- **Approving a dismissal:** this closes the finding, even when it was the wrongly dismissed one.
- **Data:** one board shared by all visitors. A restart or **Reset** restores it.
- **Not included:** sign-in, scanner or ticket connectors, a database, a model.
