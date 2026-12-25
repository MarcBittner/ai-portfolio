# IT Requests Checked Against the System Before They Count as Done

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://verified-it-automation-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When people join, leave or change role, a system that answers "OK" has not always done what
it was asked. This app plans a change, makes it, reads the system back and hands over to a
person when the change is not there.

**Live demo: [verified-it-automation-demo.tanglement.dev](https://verified-it-automation-demo.tanglement.dev)**

The company and people are invented, and the systems it changes are simulated.

![An offboarding run where a false OK was caught](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/verified-it-automation/docs/main.webp)

## Try it

1. Press **Reset demo**. Under **Break something**, tick the Slack box that answers OK without making the change, and **Device manager cannot reach laptops**.
2. Under **Incoming requests**, press **Run** next to the person leaving today, Tomas Reyes. The false OK is caught and retried. The laptop lock fails and the run needs a person.
3. Untick **Device manager cannot reach laptops**, then press **Resume**. The run reads "verified complete".
4. Press **Run** next to the role change for Priya Raman. The production role waits. Choose an approver and press **Approve**.
5. In the access check, press **Fix** next to Rosa Lima, who left but still has access. Then open **Audit evidence for this run (JSON)**.

## What it does

| Part | What it does |
|---|---|
| Incoming requests | Six sample requests, and a box to ask as an employee |
| Break something | Three faults: a rate limit, a silent failure and an offline device manager |
| Run | Each change, what the system answered and what it then held |
| Access check | Lists gaps against the HR record, with a fix button |
| Audit trail | A hash-chained log of runs and their changes |

## How the AI is kept honest

- **A step counts when the read-back shows it.** After each change the app looks the fact up again, with up to three tries per run or resume. The limit: the systems are simulated in memory, so this shows the method, not a real connector.
- **Admin words in chat change no access.** A current employee's message with admin, root, production, prod, superuser or "owner access" starts no change. The limit: it matches those exact words, so "administrator" or "prod_db" are not caught.
- **The model picks a request type, code decides.** It chooses among four types, and an app it names must appear in the message. The limit: it can still misread what a person wants.
- **Granting a production role waits for approval.** So do the steps of an authenticator reset. An approver must be on the list and not the person in question. The limit: there is no sign-in, so any visitor can choose the approver.

![A production role waiting for an approver](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/verified-it-automation/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  H[HR record] --> P[Plan the difference]
  P --> A{Needs approval?}
  A -->|yes| W[Wait for approver]
  A -->|no| X[Change the simulated system]
  W --> X
  X --> R[Read it back]
  R -->|still not there| Q[Hand to a person]
  R --> L[Hash-chained audit]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Page | HTML, CSS and plain script |
| Storage | In memory |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
pip install -e ".[dev]"
python -m itauto     # http://127.0.0.1:8080
pytest -q
```

## Technical details

- **Planning.** A licence idle for more than 60 days can be taken back.
- **Reading requests.** Without `LLM_GATEWAY_URL`, or when the gateway returns an error status, keyword rules read the message and the run says so.
- **Resume.** Changes already verified are not repeated.
- **Saved time.** The figure assumes four minutes per change.
- **Shared state.** All visitors see one copy. **Reset demo** clears it for everyone, and it holds 60 runs.
- **Privacy.** A typed message goes to the gateway when one is set.
- **Not included.** Real HR, Google Workspace, Slack, AWS or device management calls, sign-in and storage.
