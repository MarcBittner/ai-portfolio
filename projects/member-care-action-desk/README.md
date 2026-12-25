# Member Care Action Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-care-action-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health plan wants to nudge a member to refill a medicine or book a visit, without contacting the wrong person in the wrong way. This app finds a member's open care gaps, drafts a message for each and checks each proposed action.

**Live demo: [member-care-action-desk.demo.tanglement.ai](https://member-care-action-desk.demo.tanglement.ai)**

All plans and members are invented. Nothing is sent or booked.

![Two proposed actions for a member, each with evidence, policy, message and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-care-action-desk/docs/main.webp)

## Try it

1. Press **Run agent**. Two care gaps appear, each with its evidence, plan policy, message and checks. Press **Approve** on one and the operations log shows "executed (simulated)".
2. Under **Member**, pick "No consent on file" and press **Run agent**. Both actions are blocked on consent.
3. Pick "Bad data (invalid bundle)" and run it. The bundle is rejected with its errors, and nothing is proposed.
4. Under **Plan**, pick BluePeak Mutual and run it. The refill gap becomes a plain message, which this plan approves on its own.
5. Press **Change: reach more members**. The release gate answers "BLOCKED" because unsafe actions would get through.

## What it does

| Part | What it does |
|---|---|
| Run agent | Takes a plan, a member and a local hour, and shows each action with a trace of the steps |
| FHIR R4 bundle (editable) | The member record, shown in an editable box |
| Release gate | Runs labelled cases and compares each class |
| Operations for this plan | Figures on recent runs and recent audit entries |

## How the AI is kept honest

- **Code decides whether a gap exists, and the model only words one message per run.** Other actions use a fixed template. The limit: the gap rules are simplified and are not certified quality measures.
- **A draft with a listed clinical word is replaced by the template.** The same applies to a few promise phrases. The limit: the lists are short. "insulin" and "asthma" pass.
- **An action that fails a check is not queued for approval.** The checks cover the tool, consent, sending hours, wording, opt-out text and a cited policy. The limit: you can change the consent and the hour in the page.
- **Each plan has its own rules.** Asking for a member under the other plan returns not found. The limit: there is no sign-in, so anyone can switch plans in the page.

![The release gate blocking a change that lets unsafe actions through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-care-action-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[agent.py: run]
  G --> F[fhir.py: validate]
  G --> P[gaps.py]
  G --> R[retrieval.py: plan policy]
  G --> L[llm.py] -->|LLM_GATEWAY_URL| M[Model gateway]
  G --> C[controls.py: checks]
  A --> E[evals.py: release gate]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory: review queue, audit entries and run counts |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and bash. Run these from this project's folder.

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://127.0.0.1:8093. For model drafts, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` and picks the model. Without it each message is the template.

## Technical details

- **Gaps:** share of days covered by recent refills against the plan's bar; a missing or old mammogram for women of screening age; and a recent emergency visit with no outpatient follow-up within a week.
- **Policy lookup:** a BM25 search over the passages of one plan.
- **Record check:** it checks some required fields of five FHIR resource types, not the full standard.
- **Privacy:** with a gateway set, the member's first name, the plan name, the purpose of the message and your network address are sent to it.
- **Release gate:** its cases are written by hand. It does not test the model's wording.
- **Shared state:** visitors of one server share the review queue, audit entries and counts, and a restart clears them.
- **Not included:** authentication, a database, and real record or messaging systems.
