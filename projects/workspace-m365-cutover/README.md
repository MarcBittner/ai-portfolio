# Google Workspace to Microsoft 365 cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://workspace-m365-cutover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Qwen2.5 3B](https://img.shields.io/badge/model-Qwen2.5_3B-615ced)

A company is moving its mail, calendars and files from Google Workspace to Microsoft 365. The
person running the move needs to know what will break, who goes which night, and whether
everything arrived. This app answers those questions for an invented company of 30 people.

**Live demo: [workspace-m365-cutover-demo.tanglement.dev](https://workspace-m365-cutover-demo.tanglement.dev)**

All people, files and numbers are invented. Nothing connects to a real Google or Microsoft account.

![Readiness screen listing what blocks each person from moving](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workspace-m365-cutover/docs/main.webp)

## Try it

1. On **Readiness**, read the top row: 17 of 28 people are ready and 13 blockers are open. Press **Mark all blockers fixed**. Now 28 of 28 are ready, over 6 move nights.
2. Open **Move waves**. Set **People per night** to 4 and press **Re-plan**. The plan grows to 9 nights.
3. Under **Notice to one person**, pick Alma Rivera and press **Draft notice**. A message appears, with a line saying whether a model or the fixed template wrote it.
4. Open **After the move**. Press **Run it** beside Alma Rivera. Her mail counts match and the next step reads **Sign off**. Bo Chen still needs repair by hand.
5. Open **Access by role**. Press **Download change list** to get a CSV, then **Mark all done**.

## Screens

| Screen | What it does |
|---|---|
| Readiness | Lists what blocks or needs checking, with the fix |
| Move waves | Books people into nights and drafts each person's notice |
| After the move | Compares mail, events, files and shares for the pilot night |
| Access by role | Lists group access to remove or add before it is copied |

## Why it is built this way

- **Blockers hold people back.** A person with an open blocking item is left out of the waves. It only knows the ten rules in the code.
- **Calendar delegates travel together.** An assistant moves the same night as the calendar they manage. This holds for the one delegate link each person has in the data.
- **Counts decide sign-off.** The next step comes from four source and target counts. Matching counts do not prove that file contents match.
- **Model wording is checked.** A draft must keep the address, move night and to-dos, with no new numbers or links, or the template is shown. The check does not judge tone or new wording without numbers.

![Pilot night counts, with one person signed off and one needing repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workspace-m365-cutover/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|choices| A[FastAPI]
  A --> R[Rules, waves, reconciliation, access]
  D[Invented tenant data] --> R
  A --> N[Notice check]
  N -->|draft request| G[Model gateway]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Page | One HTML file with plain JavaScript |
| Model | Qwen2.5 3B behind a model gateway, optional |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/workspace-m365-cutover
./run.sh
```

Then open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to a gateway with an OpenAI style chat route to get model drafts.

## Technical details

- The server keeps no visitor state. Your choices are sent with each request and are gone on reload.
- Limits used: a 50 GB mailbox plan, a 400 character SharePoint path, and the file name characters SharePoint rejects.
- Without a gateway, or when it times out after 25 seconds, the notice is the template.
- A draft request sends the invented person's notice to the gateway and nothing else.
- Not included: reading a live tenant, copying data, and setting up directory or sign-in policy.
- Tests cover the rules, wave limits, reconciliation, access changes, the notice check and the API.
