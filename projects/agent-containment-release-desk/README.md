# agent-containment-release-desk

A customer-support AI agent answers members on chat, voice and email. Someone has to own it: decide what it should take on next, decide which changes may reach members, and decide which manual risk processes (credit bureau disputes, card disputes) can become automated workflows without losing control. This is a small working version of the desk that person would use.

All data is synthetic: 600 logged conversations, six candidate agent changes, eight dispute cases.

**Live:** https://agent-containment-release-desk-demo.tanglement.dev (no sign-in)

## Try this (about 3 minutes)

1. **The agent, by channel.** Chat, voice and email each show how many contacts the agent resolved, a 90% range for that rate, and member satisfaction against a floor. Voice sits closest to the floor.
2. **Where members get stuck.** The bars show why contacts went to a person. Click *Change payment due date* in the journey table: the page lists real handoffs with the conversation text.
3. **A target is a range with its assumption.** Each journey has an observed rate, a target range and a ceiling. Card disputes, fee reversals, bankruptcy notices and account closure show no containment target: policy always sends them to a person, so the goal there is a clean handover.
4. **Changes and rollback.** Open *Approve fee reversals up to $25*: blocked, because money moves without a person. Open *Never hand off when the member asks for a person*: containment goes up, voice satisfaction falls under the floor, blocked. Open *New tool: change payment due date* and release it in stages (5%, 25%, 100%). Open *Ask for the dispute reason before handing off*, tick the regression switch and release: at 25% the rollback rules trip and members go back to the previous version.
5. **Automating disputes.** The process table decides for each process whether to delete, fix, automate or send to engineering, what to build it with, where a person stays, and what it is worth a year. Run *CD-201* (card dispute) or *BD-101* (bureau dispute): the workflow gathers evidence, classifies the case, proposes an action and stops at a person. Press Approve to see the audit line.

## Why it is built this way

- **A higher containment number is not the goal.** Containment is judged next to satisfaction, and some contacts should never be contained. The gate rejects a change that "wins" by trapping members.
- **Code decides, the model only words.** Classification, checks, rollback rules and the audit list are plain code with tests. The optional handoff note can come from a model; it is rejected if it does not name the case or claims a decision was made.
- **People stay at money and closure.** Every dispute workflow ends at a person for closing the case and any provisional credit.
- **Before and after is part of the design.** The result table is modelled from the process table and says so; after launch it is replaced with measured volume, handle time and error rate.
- **Honest limits.** The conversations are generated, the "replay" applies each change by rule and is not a real agent run, and the release stages are simulated. A live canary would still be needed.

## Technical details

- Python 3.11, FastAPI, one static page with no build step. `src/ops_desk/`: `data.py` (seeded contact log), `metrics.py` (scorecard, Wilson interval, journey ranking), `gate.py` (replay checks, staged release, rollback rules), `workflows.py` (process framework, dispute workflow, audit list), `llm.py` (shared gateway client; offline when no gateway is set).
- Gate checks: overall containment may not fall by more than one point; each channel's satisfaction must stay at or above 4.0; no conversation that policy sends to a person may be closed by the agent. Rollback rules in the canary: satisfaction under the floor, containment down more than three points against control, or any violation.
- `GET /health` returns 200. State is in memory; `POST /api/reset` clears the release log and audit list.
- Tests: `pytest` in this directory (`pip install -e ".[dev]"`).
