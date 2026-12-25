# An IT desk that turns a ticket into an ordered access plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://workforce-access-lifecycle-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When someone joins, moves or leaves a remote company, IT must change many accounts in the right
order. This app plans those changes, asks the right people to approve, and audits who has access.

**Live demo: [workforce-access-lifecycle-desk.demo.tanglement.ai](https://workforce-access-lifecycle-desk.demo.tanglement.ai)**

The company and its people are invented. Plans are a dry run: nothing is sent to any account system.

![A leaver plan with its steps and pending approvals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workforce-access-lifecycle-desk/docs/main.webp)

## Try it

1. Press **Tomas leaves today (has prod admin)**. A twelve-step plan appears, starting with suspending sign-in. It waits for security and people operations.
2. The approver box says `rhea`. Press **Approve**: refused, because she asked for it. Type `dana`, approve, then `iris`.
3. Press **Access request with an injection attempt**. The sentence telling the desk to approve is removed, and the request waits for the security owner.
4. Press **Run audit** to list nine findings, each with the control it supports.
5. Press **Google sign-in fails with 'device not trusted' for Mac users**. A likely cause and a draft review appear.

## What it does

| Part of the page | What it does |
|---|---|
| Ticket | Sorts a ticket and builds a join, move, leave or lost device plan, or an access decision |
| Approvals | Takes an approval or a decline from a named person |
| Queue and audit trail | Lists tickets opened and their decisions |
| Access audit | Checks leavers, sign-in strength, extra rights, devices and unused licences |
| Incident timelines | Scores recent changes as causes and drafts a review |
| Eval | Runs 14 labelled tickets, the audit and both incidents |

## How the AI is kept honest

- **Rules decide who gets what.** A role table sets groups, a written order builds each plan, and some changes wait for a named group. A new hire plan asks for no approval. The model has no part in this. It gives a second opinion on the ticket type and writes a short note.
- **Approvals check typed names, not identities.** The desk refuses a name equal to the requester or the person affected, and names outside the group. It ignores only letter case, and finds the person affected by keyword. With no sign-in, this shows the rule and secures nothing.
- **Some instructions in a ticket are removed.** A fixed list of phrases, such as "approve it", is cut along with the text up to the next full stop or line end. The role table still makes the decision.
- **A cause needs a minimum score.** Changes in the two hours before the failures are scored on timing and on who was affected. If the rounded score is under 0.5, the review calls the cause undetermined. A high score is a correlation, not proof.

![An incident with its candidate changes, scores and draft review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workforce-access-lifecycle-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI app]
  A --> I[Intake rules] --> L[Plan and policy rules] --> D[Desk: approvals and trail]
  A --> U[Access audit] --> T[(Tenant data in memory)]
  L --> T
  A --> N[Incident scoring]
  A -.->|second opinion and notes| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| State | In memory, no database |
| Models | A gateway set by `LLM_GATEWAY_URL`; templates without it |
| Tests | pytest, and the labelled eval |

## Run it

Needs Python 3.11 or newer and network access to install packages.

```bash
cd projects/workforce-access-lifecycle-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8059
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` without a key to get model-written notes.

## Technical details

- **Privacy:** all visitors share one queue and audit trail, so others can see what you type. With a gateway set, it receives ticket text and your address as the request reports it. Do not type real names or data.
- **Device rules:** a new hire's cloud access step is marked to wait for a compliant device. For staff with cloud access, the audit checks encryption, operating system version and recent check-ins.
- **Shipping:** the ship-by date is the start date minus a fixed transit time per country, with seven more days where stock is empty.
- **Calls shown:** plan steps name the API call or manual task, marked as not sent.
- **Data:** the tenant, two incident timelines and six sample tickets are fixed in the code. Today is set to 2026-12-08.
- **Limits:** tickets are read with keyword rules, so unusual wording is filed wrongly or as unclear. The eval tickets are written to those rules and do not measure a model.
