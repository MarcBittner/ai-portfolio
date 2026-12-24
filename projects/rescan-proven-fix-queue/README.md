# rescan-proven-fix-queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rescan-proven-fix-queue-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A security engineer has to get cloud findings fixed within SLA, and later show an auditor the proof. A ticket marked "done" is not proof. This demo merges repeated scanner alerts into one finding, sets its due date, and closes it when a rescan passes.

**Live demo: [rescan-proven-fix-queue-demo.tanglement.dev](https://rescan-proven-fix-queue-demo.tanglement.dev)**

The data is invented. No real cloud account or scanner is connected.

![The queue, with the export bucket selected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rescan-proven-fix-queue/docs/screenshot.png)

## Try it

1. The finding **Customer export bucket is readable by anyone** is already selected. The team marked its ticket done. It reads **Ticket done, not proven** and 2 d left. Press **Check the fix: rescan**. You see **Rescan failed**: the bucket policy still allows anyone. The state reads **Reopened: rescan failed** and the due date has not moved.
2. Press **Accept the risk** (the fields are filled in). It is refused, because a critical finding on an internet-facing resource has to be fixed.
3. Press **Draft note to engineering**. You see a note with the resource, severity and due date, and a line saying whether a model or the rule-based template wrote it.
4. Press **Simulate the full fix, then rescan**. You see **Rescan passed**, the state **Closed: rescan passed** and the tag **SLA met**.
5. Press **Download audit evidence (CSV)**. The row for this finding shows `closed_by_rescan` yes, `within_sla` yes, `reopened` 1 and its history.

If someone else has already closed that finding, the screen says so. **Reset sample data** puts the sample back for every visitor.

## What it does

| On the screen | What it is for |
|---|---|
| **Check the fix: rescan** | Reads the resource's settings again and closes the finding if they pass |
| **Accept the risk** | A time-limited exception with an approver and a compensating control |
| **Draft note to engineering** | A message to the owning team with the due date and what the last scan saw |
| **Download audit evidence** | One CSV row per finding: due date, state, proof, exception and history |
| **set aside as noise** | Alerts left out of the queue, each group with its reason |

![After the guided path: the rescan passed and the history shows the failed one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rescan-proven-fix-queue/docs/detail.png)

## Why it is built this way

- **A finding closes through a passing rescan.** A ticket is a claim, and an audit needs proof. Limit: here the rescan reads sample settings, not a real cloud.
- **The due date is set at the first alert and stays.** Reopening a finding or accepting its risk does not move it, so paperwork cannot buy time. Limit: a reset, a restart or a new day starts the sample over.
- **Severity follows exposure.** Internet-facing with sensitive data goes up one level, and an empty sandbox goes down one. The screen says which applied. Limit: exploit data is not considered.
- **Code checks the note a model writes.** It must name the resource, severity and due date. A new figure in digits, a month name, a second severity word or a plain claim of a fix brings back the template. The account number is not sent. Limit: a claim worded another way can pass, so read the note before sending it.

## Architecture

```mermaid
flowchart LR
  A[Scanner alerts] --> T[Merge, set aside noise, score]
  T --> Q[Queue with SLA due dates]
  Q --> R[Rescan]
  R -->|passes| C[Closed]
  R -->|fails| Q
  Q --> X[Time-limited acceptance]
  X -->|expires| Q
  Q --> N[Note: model or template]
  Q --> E[CSV evidence]
```

`rules.py` holds merging, severity, due dates, rescan and acceptance. `data.py` holds the sample alerts and resources. `ai.py` drafts and checks the note. `api.py` serves the page and keeps the queue in memory, shared by visitors.

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI on Uvicorn |
| Page | HTML, CSS and JavaScript, no build step |
| Tests | pytest |
| Packaging | Docker |

## Run it

In a container, then open http://localhost:8080 in a browser:

```sh
docker build -t rescan-proven-fix-queue .
docker run -p 8080:8080 rescan-proven-fix-queue
```

Or with a local Python, including the tests:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m fixqueue
```

To let a model word the note, set `LLM_GATEWAY_URL` to the base address of an OpenAI-compatible gateway that picks the model and holds the key. The app sends neither. Without it, or when it fails, the template is used.

## Technical details

- Due dates count from the first alert: critical 7 days, high 30, medium 90, low 180.
- A risk acceptance needs an approver other than the owning team, a written control and an end date at most 90 days out. An expired one returns the finding to its first due date.
- The tests cover merging, due dates, failed and passing rescans, acceptance rules, the note checks, the fallback and the CSV export.
- Not included: connections to real scanners or a cloud account, sign-in, stored history, and a check that the approver is who they say.
