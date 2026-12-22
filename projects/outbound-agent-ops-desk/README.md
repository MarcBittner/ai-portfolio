# outbound-agent-ops-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://outbound-agent-ops-desk-demo.tanglement.dev

![daily targets and the reasons drafts are held](docs/screenshot.png)

Someone has to run a company's outbound sales agents day to day: are they hitting their targets, is the work good enough to send and what should change. This desk holds bad drafts, tests each proposed change on the same accounts before applying it and writes the weekly review. All accounts and people are invented.

## Try it
1. Press **Reset the day** (the day is shared by all visitors), then **Approve and send passing drafts**. Outreach and follow-ups move up but stay short of target.
2. Press **Drop personalisation to raise volume**. The change log under step 5 shows it **rejected** because more work fails.
3. Press the buttons in the **Change** column, top to bottom. Each is logged as **verified**. Then press **Approve and send passing drafts** again: all four targets are met.
4. In **4. Qualification call to account executive handoff** fill **Budget**, **Authority**, **Need** and **Timing** and press **Write handoff note**.
5. Press **Build the 1:1 summary** for results, open causes, actions and decisions needed.

## Why it is built this way
- Each change is replayed on today's accounts and applied only if nothing gets worse.
- Drafts are checked against the enriched account record, not against what the agent believed.
- Letting the agent send without approval is treated as a permissions decision and escalated.

## Technical details
- Python 3.11, FastAPI, Pydantic, one static page. State is in memory.
- `engine.py`: the quality standard (fit, buyer persona, verified email, no unsupported claim, an account-specific detail). `desk.py`: replay, approval and reports.
- Tests (pytest): nothing is sent without approval, each fix is verified by replay, worse changes are rejected, permission changes escalate.
- Not included: a language model or any sending. The agents are fixed Python stand-ins, so replays compare like with like.

```sh
docker build -t outbound-agent-ops-desk . && docker run -p 8080:8080 outbound-agent-ops-desk
```
