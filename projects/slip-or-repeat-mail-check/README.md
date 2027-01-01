# Slip or repeat: one mail with client data

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://slip-or-repeat-mail-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security manager gets a warning: a mail with client data went to a private address. Was it a first mistake, or the same thing again? This page answers that, writes the notes to send, and keeps a dated record that still checks out later.

**Live demo: [slip-or-repeat-mail-check-demo.tanglement.dev](https://slip-or-repeat-mail-check-demo.tanglement.dev)**

The insurance broker, its people, clients, files, mails and all figures are made up.

![The answer for the case, with what left and the notes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slip-or-repeat-mail-check/docs/screenshot.png)

## Try it

1. Press **Work this alert**. The answer reads "Repeat: the second time in 61 days, after a talk in September." A yellow line says the product's own alert list would miss the September mail.
2. Press **within 30 days**. The answer turns to "Slip", the note to the manager disappears, and the line under the choices counts 8 missed repeats and 1 slip sent to a manager.
3. Press **within 12 months**. It is a repeat again, with 0 missed repeats and 8 slips sent to a manager.
4. Press **Download the record**. Unzip it and run `python verify.py`. It reports OK.
5. Open **The 60 practice cases behind that sentence** to see each case, its answer and the reason.

**Take the tour** has four stops. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Answer | Slip, repeat, nothing to coach, HR and Legal, or the record does not say |
| What left | File, client, number of people, where it went, whether it arrived |
| Four questions | Each answer with the line it rests on |
| Legal facts | What Legal needs, with "UNKNOWN" for whether it was opened |
| Notes | To the sender, and for a repeat to the manager |
| Evidence record | Originals, a list of every touch, a ZIP with a checker |
| Two answers | For a yearly audit question, and for a client, held until Legal decides |

## Who runs it this way

Public documents, read as search excerpts. No vendor service is used.

- Purview [alert investigation](https://learn.microsoft.com/en-us/purview/dlp-alert-investigation-learn): decide whether an alert is real, investigate, remediate, which can mean user training. Its alert dashboard keeps alerts 30 days, the Defender portal six months.
- The [audit log schema](https://learn.microsoft.com/en-us/office/office-365-management-api/office-365-management-activity-api-schema) names the mail warning events and their message fields.
- [Message trace](https://learn.microsoft.com/en-us/exchange/monitoring/trace-an-email-message/message-trace-modern-eac) is the delivery log. It says delivered, not opened.
- [NIST SP 800-86](https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-86.pdf): keep a log of who handled evidence and when, and examine copies.
- New York's [72 hour notice](https://www.law.cornell.edu/regulations/new-york/23-NYCRR-500.17) starts once an [incident](https://www.law.cornell.edu/regulations/new-york/23-NYCRR-500.1) is determined. For health data, [45 CFR 164.402](https://www.law.cornell.edu/cfr/text/45/164.402) presumes a breach unless a risk assessment shows a low probability.

## Why it is built this way

- **Lines become mails, then people.** Lines join on the message id, people on the account, files on their fingerprint. A renamed file is still the client list.
- **A guess is never written down.** With no acting user or no delivery line, the answer names the missing field and no note is written.
- **The rule is tried before it is signed.** 60 cases carry answers written by hand before the code. The page counts both mistakes apart.
- **The record can be checked without us.** Each list line holds the fingerprint of the one before. `verify.py` needs only Python.
- **The page does not decide what Legal decides.** No countdown runs, and "No incident" is held.

![The four questions and the evidence record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slip-or-repeat-mail-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[One HTML page] --> A[FastAPI app.py]
  A --> J[judge.py: lines, mails, people]
  J --> N[notes.py: fixed texts]
  A --> R[record.py: originals and list]
  R --> D[(SQLite)]
  R --> Z[ZIP with verify.py]
  J --> F[(case and practice JSON)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite, JSON files, zoneinfo for office time |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/slip-or-repeat-mail-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn slipcheck.app:app --port 8080
```

## Technical details

- **Privacy:** no sign-in. A random cookie keeps each visitor's record apart, and a restart empties it. Nothing typed is taken.
- **Limits:** 500 visitors and 300 list lines each. Social security numbers are never stored or shown.
- **Data:** made-up events. Not every field name was checked against the schema page. Attached files are not copied.
- **Tests:** the 60 cases under all three rules, the joins, the failure cases, and a changed byte that makes `verify.py` fail.
- **Assumptions:** the staff list holds private addresses, days count on the Pacific calendar, and 30, 90 and 365 days are our example, not a standard. The labels are our judgment.
- **Left out:** alert lists, rule tuning, searches, sending mail, legal advice, and a model.
- **Main choice:** fixed rules and texts, not a model, so each sentence can be traced to a record.
- **Ten times the size:** read events and delivery lines from their systems and keep the case record in a database.
- **People's data:** none here. Real records fall under local privacy law, including where they are kept. Legal decides on notices.
