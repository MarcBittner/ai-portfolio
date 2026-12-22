# agent-containment-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-containment-release-desk-demo.tanglement.dev

![support agent desk with results by channel and reasons for handoff](docs/screenshot.png)

A support AI agent answers members on chat, voice and email, and one person has to answer for it. This desk helps that person choose what the agent takes on next, block changes that would hurt members, and turn manual dispute work into workflows that still stop for a person. All data is invented: 600 conversations, six proposed changes and eight dispute cases.

## Try it
1. On **1 · The agent**, compare chat, voice and email. In the journey table click **Change payment due date** to read the conversations that were handed to a person.
2. On **2 · Changes and rollback**, click **Approve fee reversals up to $25 without a person**: blocked, because money would move without a person. Click **Never hand off when the member asks for a person**: blocked, because voice satisfaction falls under the floor of 4.0.
3. Click **Ask for the dispute reason before handing off**, tick **inject a regression at 25% of traffic** and press **Release in stages (5% → 25% → 100%)**. It rolls back at 25% and shows which rules tripped.
4. On **3 · Automating disputes**, click case **CD-201**. The workflow gathers evidence, proposes an action and waits. Press **Approve as a person** to see the audit line.

## Why it is built this way
- A high share of contacts closed by the agent is not the goal. It is judged next to member satisfaction, and contacts that move money or close a case must go to a person.
- Plain code with tests does the checks, the rollback and the audit list. A model may only word the handoff note.
- Each journey gets a target range with its stated assumption, because one number would hide how little is known.

## Technical details
- Python 3.11, FastAPI, one static page with no build step.
- `src/ops_desk/`: `data.py` (seeded contact log), `metrics.py` (rates, 90% ranges, journey ranking), `gate.py` (replay checks, staged release, rollback), `workflows.py` (dispute workflow and audit list), `llm.py` (optional model client, set by `LLM_GATEWAY_URL`).
- A change is blocked if overall containment falls more than one point, any channel's satisfaction drops below 4.0, or the agent closes a case that policy sends to a person.
- Tests (pytest) cover the gate, release and rollback, the rule that every case waits for a person, and the ranking.
- Not included: a real agent run (a change is applied to the log by rule), real traffic in the release stages, sign-in, saved state.

```sh
cd projects/agent-containment-release-desk && docker build -t agent-containment-release-desk . && docker run -p 8080:8080 agent-containment-release-desk
```
