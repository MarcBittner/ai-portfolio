# Application security architecture desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-architecture-engagement-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security architect joining a new client has to decide which application to look at first,
write down the risks, and tell leadership where things stand. This app walks through that
work for six sample applications.

**Live demo: [security-architecture-engagement-desk.demo.tanglement.ai](https://security-architecture-engagement-desk.demo.tanglement.ai)**

The applications, owners and data are invented.

![Six applications ranked by open risk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-architecture-engagement-desk/docs/main.webp)

## Try it

1. On **Portfolio**, click the **Customer portal** row. Its risk register opens, with a score and a required control for each threat.
2. On "Users reach other users' records", press **Close with evidence** with the box empty. It is refused. Type a sentence of at least 10 characters and press it again.
3. On **Pipeline**, press **Load a risky workflow**, then **Review pipeline**. The verdict is BLOCK. Press **Load a hardened workflow** and review again. It passes.
4. On **Leadership status**, press **Update status**. A colour, the open gaps by rating and up to three next actions appear.

## Screens

| Screen | What it does |
|---|---|
| Portfolio | Ranks the six applications by the summed score of gaps in the starting register |
| Register | Threats for one application, with control, proof, framework references and CSV download |
| Pipeline | Reviews a GitHub Actions workflow of up to 20,000 characters |
| Pattern & test scope | Writes a design pattern document and drafts a penetration test scope |
| Leadership status | Rolls your decisions up into a short update |

## Why it is built this way

- **Rules decide, and no model is called.** Most threats depend on facts declared about each application, such as internet access. Two apply to all six. The main score is likelihood times impact. The limit: nothing is scanned.
- **Closing a risk needs a written note.** The server refuses a note shorter than 10 characters. The limit: it does not read the note or check the evidence.
- **Accepting a High risk needs an outside approver.** To accept a High or Critical risk, the approver box must name someone other than the owning team. The limit: it is free text, so "Digital channels team" passes.
- **Accepted risks stay in the exposure score.** Accepting does not lower the score. The limit: the Red, Amber or Green colour counts only open risks, so accepting them all turns it Green.
- **The pipeline review reads the file and does not run it.** It looks for known patterns, such as unpinned actions and piped install scripts. The limit: a shell step with "echo trivy" counts as scanning.

![A risk register with decisions on the customer portal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-architecture-engagement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Catalogue: controls, threats, applications]
  C --> E[Register, status, documents]
  A --> P[Workflow review with PyYAML]
  B -->|decisions, kept in the page| A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| Workflow parsing | PyYAML |
| Storage | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-architecture-engagement-desk
pip install -e ".[dev]"
pytest -q
uvicorn sead.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Decisions:** they are held by the open page and lost on reload. The server checks them again each time it builds a status.
- **Privacy:** no sign-in and no stored data. A pasted workflow is sent to the server to be read and is not saved by the app.
- **Due dates:** an open gap gets a number of days set by its rating, such as 30 for Critical. No calendar dates are kept.
- **Documents:** the pattern document and the CSV show the starting register, without your decisions.
- **Framework references:** NIST 800-53, CIS, CSA CCM and ISO 27001 references sit beside each control in `catalogue.py`. Two controls have no CCM reference. They are a starting map, not an audit result.
- **Pipeline review limits:** it covers only the patterns in `pipeline.py`. A workflow with a bare word in its list of steps ends in a server error.
- **Not included:** assessing a real application, scanning a cloud account, or replacing a reviewer.
