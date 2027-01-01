# Who still has access after their last day?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://forgotten-app-leaver-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A new IT manager needs to know whether people who left can still log in. A forgotten account can sit in an app
that nobody told IT about, while Finance pays for it. This app builds the list of apps first.

**Live demo: [forgotten-app-leaver-check.demo.tanglement.ai](https://forgotten-app-leaver-check.demo.tanglement.ai)**

The firm, people, apps, prices and files are made up. Nothing is connected to a real system.

![The result with the account that is still open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forgotten-app-leaver-check/docs/screenshot.png)

## Try it

1. Press **Check everyone who left**. In the 12 apps behind the company sign-in, 10 of 14 people lost all access the same day, 3 were closed late, none still has access and 1 was closed too early.
2. Choose **Also apps Finance paid for in the last 12 months**. 23 apps are checked and 3 are not. The card shows Maren Oduya: **Design Board** open for 45 days, and "Hand over the Friday asset export first".
3. Open **23 apps checked, 3 not checked**. You see why each list is missing, and one charge to ask Finance about.
4. Press **Download the evidence (CSV)**. It holds every leaver against every app.

## What it does

| Part | What it does |
|---|---|
| Which apps do we check? | Joins the sign-in list, the Google log and the card statement |
| Result | One sentence, then the worst case with its next step |
| Lists below | The other cases, with hours |
| Apps checked line | Apps with no usable list, unnamed charges |
| How often would this be wrong? | Both mistakes, counted |
| Reset sample data | Back to the first visit |

## Why it is built this way

- **A name alone never decides.** The match uses the employee number, then a work address or former address, then a private address HR holds. A name, or an address two people have had, goes to the app's owner with both people shown.
- **The day ends where the person works.** `timing.py` uses Python's `zoneinfo`. On November 1, 2026 Denver changes its clocks; Calgary and Pune do not, under the pinned time zone data (`tzdata==2026.6`).
- **Closed means the app's own record says so.** A suspended Google account does not close an app with its own password. A record with no closing time reads "time not proven".
- **No list is not a clean list.** A missing list, a list from before the quarter ended and a list cut off at 100 rows count as not checked, in the first sentence.
- **It can be wrong, and says how often.** On the second firm, 13 leaver accounts outlived the last day. The widest choice found 8, missed 5, named 1 working person's account and sent 1 account to a person. The cases are ours, so this shows only that the rules work as written.

![The apps that were checked and the ones that were not](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forgotten-app-leaver-check/docs/detail.png)

## Who runs it this way

Each address was opened on January 1, 2027.

- Access ends at termination: [PCI DSS 8.2.5, quoted by Microsoft](https://learn.microsoft.com/en-us/entra/standards/pci-requirement-8).
- Accounts: [CIS 6.2](https://csf.tools/reference/critical-security-controls/v8-1/csc-6/csc-6-2/), [CIS 5.1](https://csf.tools/reference/critical-security-controls/v8-1/csc-5/csc-5-1/).
- "Same day" is the made-up firm's own rule: [NIST PS-4](https://csf.tools/reference/nist-sp-800-53/r5/ps/ps-4/) leaves the limit open.
- Leavers' apps: [Google's steps](https://knowledge.workspace.google.com/admin/users/maintain-data-security-after-an-employee-leaves), [accessed apps](https://knowledge.workspace.google.com/admin/apps/control-which-apps-access-google-workspace-data).
- Formats: [users](https://developers.google.com/workspace/admin/directory/reference/rest/v1/users), [token events](https://developers.google.com/workspace/admin/reports/v1/appendix/activity/token), [SCIM](https://www.rfc-editor.org/rfc/rfc7643), [zoneinfo](https://docs.python.org/3/library/zoneinfo.html).

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> C[check.py]
  F[Made-up files] --> L[files.py] --> C
  C --> S[apps.py: one app list]
  C --> M[match.py: whose account]
  C --> T[timing.py: same day]
  C --> E[evidence.py: CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | CSV and JSON files in the image, no database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/forgotten-app-leaver-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn leavercheck.main:app --port 8080
```

## Technical details

- **Privacy:** no sign-in, nothing uploaded or stored. The choice is sent with each request.
- **Data:** `tools/make_firm.py` makes both firms from fixed seeds. The right answers are in `tools/`, outside the app. The Google admin log follows the documented [SUSPEND_USER event](https://developers.google.com/workspace/admin/reports/v1/appendix/activity/admin-user-settings).
- **Tests:** each planted case, the clock change, unusable lists, the same file twice.
- **Assumptions:** card names and Google app names are mapped by a short table in `apps.py`.
- **Left out:** new starters, laptops, a review of everyone's rights and unused licences. The forgotten account tests the main duty: one owner for the whole list.
- **Main choice:** fixed rules, no AI model, so the same files give the same answer. A model guessing at names was the option not taken.
- **At ten times the size:** store imports in a database and run the check on a schedule, not on each request.
- **Staff data and law:** the demo holds only made-up people. A real firm would have notice duties in Alberta ([guidance](https://www.alberta.ca/personal-employee-information.aspx)) and India's data protection act, whose section 7 covers employment use ([text](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf)). United States duties were not checked.
