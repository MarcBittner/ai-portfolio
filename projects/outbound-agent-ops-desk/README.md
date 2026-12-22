# outbound-agent-ops-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)

Outbound AI agents research accounts, pick contacts and draft messages. Someone has to check, every day, that they hit their activity targets and that the work is good enough to send. This is that person's desk.

**Live:** https://outbound-agent-ops-desk-demo.tanglement.dev (all accounts and people are invented)

## Try this (about 3 minutes)

1. **Read the KPIs.** Accounts researched, contacts validated, outreach executed, follow-ups completed, each against its target.
2. **Approve the drafts that pass.** Only approved work counts as executed. Held work cannot be approved at all.
3. **Fix a root cause.** Each held reason names where the fix lives (prompt, composer tool, data input, workflow configuration). A change needs a named approver and is replayed on the same accounts first. It is applied only if nothing gets worse.
4. **Try the two changes that should not go through.** Dropping personalisation is rejected by the replay. Letting the agent send without approval is escalated as a permissions decision.
5. **Log a qualification call.** Budget, authority, need and timing become a handoff note for the account executive, with feedback for the agent.
6. **Build the 1:1 summary.** Results, open root causes, corrective actions, decisions needed and coaching.

Try the follow-up change (bottom of the list) first: it is rejected while the message and contact problems are open, because more volume would mean more bad work. After the quality fixes it is verified.

## What is and is not real

The agents are deterministic stand-ins written in Python, not a language model, so each replay compares the same inputs and gives the same answer. Accounts, contacts and signals are seeded and invented. Nothing is sent anywhere.

## Technical details

Python 3.11, FastAPI, Pydantic, one static page. The quality standard (`src/agentops/engine.py`) checks every draft against the enriched account record, not against what the agent believed: fit to the ideal customer profile, buyer persona, verified email, no unsupported claim, an account-specific detail. State is in memory and shared by everyone using the page; **Reset the day** restores it.

```bash
./run.sh            # http://127.0.0.1:8080
pytest -q
```
