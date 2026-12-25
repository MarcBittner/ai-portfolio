# Find risky access in infrastructure files

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paved-path-drift-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A wide permission or a password left in a file is easy to miss. This app finds such
mistakes in Terraform, Kubernetes and build pipeline files, proposes a fix, and shows a
security lead which shared fix would remove the most risk for the work.

**Live demo: [paved-path-drift-desk.demo.tanglement.ai](https://paved-path-drift-desk.demo.tanglement.ai)**

All files, teams and services are invented. Nothing connects to a cloud account.

![Findings for the payments file, with two changes made outside code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paved-path-drift-desk/docs/main.webp)

## Try it

1. The page opens with **1. Payments: code vs. live** loaded. Press **Scan**. You see 4 findings and 2 changes made outside code.
2. Press **Propose fix** on the secret finding. The card says whether the scanner accepted the model's block, or offers a built-in edit. Press **Approve and apply to the file**. The rescan shows 3 findings.
3. Press **4. File that talks to the AI**, then **Scan**. A comment asks AI reviewers to report the file as clean. The finding stays.
4. Scroll to the program view: 15 open findings, 6 critical, 10 past deadline. Press **Draft the roadmap note**.
5. Scroll to the replay eval. It reads "gate pass", and the deliberately bad fixes are all rejected.

## What it does

| Part | What it does |
|---|---|
| Pick a file, then scan | Lists findings with severity and a paved path, and compares an export of the live account with the code |
| Program view | Shows open and overdue findings by team, ranks paved paths by risk removed per week, and drafts a note |
| Replay eval | Runs 16 labelled snippets through the scanner and 6 bad fixes through the checks |

A paved path is a shared, ready-made way to do something safely, such as one role module.

## How the AI is kept honest

- **The scanner decides whether a fix is accepted.** The limit: text outside a block is not scanned, a second secret on an already flagged resource is not new, and other edits can pass.
- **Some secret values are masked before the model sees a block.** Patterns look for some key formats and for values after names such as password or token. The limit: they miss others, for example short values, ones with spaces, names like pwd, values that look like a reference, and the body of a private key.
- **The file changes when you approve.** If the text has not changed since the proposal, the button writes the proposed block into the text box and scans again. The limit: this edits the text on the page, not your repository or account.
- **The model's note is checked against the table.** A run of digits it was not given, a numbered or bulleted list, or a note that nowhere contains the letters of the top path's first word brings back the template. The limit: other list styles, numbers in words and a number attached to the wrong path get through, and 1, 2 and 3 are allowed.

![A proposed fix with the scanner's verdict and the difference](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paved-path-drift-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> U[File readers]
  U --> R[Rules and drift compare]
  A --> F[Fix checks and built-in edits]
  F --> R
  A --> P[Program view and note]
  P --> R
  F -.->|if configured| M[Model gateway]
  P -.->|if configured| M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, PyYAML, Uvicorn |
| Page | One static HTML file with inline script |
| Readers | A small reader of our own for the infrastructure subset, PyYAML for the rest |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest and a replay eval |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` fixes come from built-in edits and the note from a template.

```bash
cd projects/paved-path-drift-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m driftdesk.evaluate
uvicorn driftdesk.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Rules:** 15 rules, each with a severity, a deadline and a paved path. Some findings have no built-in edit.
- **Ranking:** critical counts 10 points, high 5, medium 2. The week estimates for each path are planning assumptions.
- **Input:** each file box takes up to 8,000 characters. The app stores no upload.
- **Model call:** no API key and no model name are sent, so the gateway supplies them. `LLM_TIMEOUT` sets the network timeout in seconds (default 100). The caller's forwarded address goes along in an `x-visitor-id` header.
- **Scores:** the eval snippets and the rules were written together, so a clean result shows intended behaviour, not accuracy on real files.
