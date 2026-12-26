# AI approval re-check desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-approval-recheck-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

A company reviews an AI system once and approves it. Then the team adds a tool, a data source or a cheaper
model, and nobody knows whether the approval still counts. This app compares the approved design with the
design now. It names the change that broke a standard, the tests to repeat and the cheapest repair.

**Live demo: [ai-approval-recheck-desk-demo.tanglement.dev](https://ai-approval-recheck-desk-demo.tanglement.dev)**

The systems, vendors, teams, notes, costs and test results are invented.

![Seven changed AI systems, and the one whose approval is void](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-approval-recheck-desk/docs/screenshot.png)

## Try it

1. The page opens on **Returns assistant**, marked "Approval void". It now reads product reviews and can send email. Alone, neither breaks a standard. Together, a planted review could make it mail out customer data. The team's note leaves out the email tool.
2. Under "Ways out", the cheapest repair is 30 hours. Set the **runs a week** of the email tool to 10 and press **Work out again**. Now a person who approves each email is cheaper, at 26 hours.
3. Press **Use this repair**. Now two tests must run again. Type 0.95 for both and press **Record results**. The attack test stays "too low", because its pass mark is 0.98. Type 0.99 and press **Record results** again.
4. Press **Approve this version**. You get a record with the facts it rests on. Press **Check the team's first version again** and the approval is void once more.
5. Open **Standards**, set **Days a copy may keep personal data** to 14 and press **Apply to all systems**. **Store applicant summaries** falls too, though its team did not touch that part. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Changed systems | The verdict for each system, its changes, broken standards with the path, ways out, tests, approval and design files |
| Standards | The limits you can change, the eight standards, the tests, the repair costs and the vendor register |

## How the AI is kept honest

- **The model does not decide.** It reads the team's note and says which changes the note mentions. The verdict, the causes and the repairs come from the two design files. The limit: a design file that leaves something out is believed.
- **A quote must stand in the note.** Code drops a match whose words are not in the note, or whose change does not exist, and the page counts the drops. The limit: a real quote matched to the wrong change passes.
- **The page says who read the note.** Without a usable answer, word rules read it. The limit: word rules miss a change that is described in other words.
- **Causes are tried, not guessed.** The app applies the changes to the approved design one by one and in pairs, and checks the standards each time. The limit: beyond pairs, or above 20 changes, it drops changes one at a time, and the set it finds may not be the smallest.
- **A test result belongs to what it measured.** Change a prompt, model, source or tool that the test covers, and the old result stops counting. The limit: results are typed in by hand, and this page does not run the tests.

![After the approval: the first version is checked again and fails](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-approval-recheck-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  Y[Two design files in YAML] --> D[design.py: read and check]
  D --> C[changes.py: list and apply changes]
  C --> K[check.py: causes, tests, approval]
  R[standards.yaml] --> S[rules.py: what can reach where]
  S --> K
  K --> F[fixes.py: cheapest repair]
  K --> P[Page]
  P -->|team's note| N[note.py: match and check quotes]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx, PyYAML |
| Page | JavaScript, HTML and CSS without a build step |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-approval-recheck-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn recheck.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **Your own system:** open **Edit the design, or paste your own**, change both files and press **Check this version**.
- **Reach:** data and text follow the flows, also through a model, until a control stops them. So the page can flag a path nobody uses.
- **Repair cost:** hours to build, plus a person's time per run times the runs in 12 weeks, plus tests to repeat. Figures: `standards.yaml`. With very many faults the repair may not be the cheapest, and the page says so.
- **Privacy:** the server gets the design files with each question and does not store them. Your browser does. With a gateway set, the note and the list of changes go to the model.
- **Model:** `LLM_MODEL` and `LLM_API_KEY` are optional. At most 60 calls an hour.
- **What the rules see:** an approval holds when no standard is broken and no test reads the change. A risk outside the eight standards is not found.
- **Limits:** 40 parts, 80 flows and 20,000 characters a file.
- **Not included:** sign-in, a signed or shared audit log, exceptions with an end date, reading designs from code.
