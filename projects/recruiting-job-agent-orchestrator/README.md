# Hiring Search Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://recruiting-job-agent-orchestrator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A search for a new hire stalls: too few people found, few replies, interviews not booked.
This app spots the stall, proposes a fix, waits for a recruiter to approve anything that
contacts a candidate, and remembers what did not work.

**Live demo: [recruiting-job-agent-orchestrator.demo.tanglement.ai](https://recruiting-job-agent-orchestrator.demo.tanglement.ai)**

The searches, candidates and outcomes are invented and simulated.

![A stalled search with its funnel and the proposed plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recruiting-job-agent-orchestrator/docs/main.webp)

## Try it

1. Pick "Low replies" and press **Analyze the sample search**. The reply rate reads 5 percent against a floor of 15. Press **Explain** for a sentence about the stall.
2. Press **Run the agent (simulated)**. It is refused: the plan has no approval yet.
3. Type a name under **approver name**, press **Approve**, then run it. Replies reach 12 percent, still short, so a second plan appears. Type the name again, approve and run, and the stall clears.
4. Pick "Stalled scheduling", analyze, approve and run, then open **Events**. The calendar tool times out once, is tried again and books.
5. Analyze any stalled search again, press **Reject**, and open **Memory**. The next plan uses a different approach.

## Screens

| Screen | What it does |
|---|---|
| Diagnosis and plans | The funnel, each stall found, its plan and the approval buttons |
| Agents | The three specialist agents, their level and their record |
| Memory | What was tried and how it ended |
| Events | The steps of each run in order |
| Audit | Approvals, rejections, runs and promotions, chained by hash |
| Eval | Scores for the three stall rules on the samples, and whether each sample ends clean |
| Bring your data | Paste one search as JSON, shaped like the samples |

## How the AI is kept honest

- **Code decides, the model explains.** The stalls and plans come from fixed rules, and a person gives each approval. The model only writes the sentence behind **Explain**. The limit: that sentence can still be worded badly.
- **Numbers are checked.** A reply with digits that appear nowhere in the facts is replaced by a fixed sentence. The limit: runs of digits are compared one at a time, so a changed decimal, a number written as a word or a real number used wrongly can pass.
- **Candidates are contacted only after approval.** Outreach and scheduling plans need an approval of that exact plan, at either level. The limit: the name is free text and there is no sign-in.
- **A tried approach is not proposed again.** Failed, rejected and successful runs are written to memory, and the next plan skips them. The limit: memory is lost when you analyze again.
- **Freedom is earned.** Two approved runs and no rejection allow promotion, and level 2 only skips approval for sourcing, which contacts nobody. The limit: the level also resets when you analyze again.

![The event list of a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recruiting-job-agent-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Stall rules]
  R --> P[Plan and approval]
  P --> S[Simulated specialist agent]
  S --> M[Memory, events, audit]
  A -->|Explain| G[Model gateway]
  G --> C[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, one static page |
| State | In memory, up to 200 sessions |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/recruiting-job-agent-orchestrator
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn jobagent.api:app --port 8030   # http://127.0.0.1:8030
```

Without `LLM_GATEWAY_URL` set, **Explain** shows a fixed sentence built from the facts.

## Technical details

- **Stall rules:** fewer than half the target sourced; a reply rate under the floor once at least 20 are contacted; a candidate waiting longer than the limit. A search exactly at half, at the floor or at the waiting limit raises nothing.
- **Privacy:** some email addresses and phone numbers typed as a name are masked, and other shapes are not. With a gateway set, **Explain** sends the finding, its proposed fix and the visitor's address to it.
- **Limits:** up to 30 explanations per analysis. The outcomes of each approach are written into the search data, so a run shows the loop, not real recruiting.
- **Not included:** real candidate systems, sign-in, a database, and a check of the audit chain.
