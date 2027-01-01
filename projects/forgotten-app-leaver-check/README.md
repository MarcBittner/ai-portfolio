# Who still has access after their last day?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://forgotten-app-leaver-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A new IT manager needs to know whether people who left can still log in. The forgotten account often sits in
an app that nobody told IT about, and Finance is paying for it. This app builds the list of apps first, then
checks every leaver against it.

**Live demo: [forgotten-app-leaver-check-demo.tanglement.dev](https://forgotten-app-leaver-check-demo.tanglement.dev)**

The firm, people, apps, prices and files are made up. Nothing is connected to a real system.

![The result with the account that is still open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forgotten-app-leaver-check/docs/screenshot.png)

## Try it

1. Press **Check everyone who left**. In the 12 apps behind the company sign-in, 10 of 14 people lost all access the same day, 3 were closed late, none is open and 1 was closed too early.
2. Choose **Also apps Finance paid for in the last 12 months**. 23 apps are checked and 3 are not. The card shows Maren Oduya: **Design Board** open for 45 days, and "Hand over the Friday asset export first".
3. Open **23 apps checked, 3 not checked**. You see why each list is missing, and one charge to ask Finance about.
4. Press **Download the evidence (CSV)**. It holds every leaver against every app.

The middle choice, **Also apps people opened with their work Google account**, shows an account that stays open although the person's Google account is suspended.

## What it does

| Part | What it does |
|---|---|
| Which apps do we check? | Joins the sign-in list, the Google log of allowed apps and the card statement |
| Result | One sentence, then the worst case with its owner, next step and repair |
| Lists below | Open, late, to confirm, unproven and early cases, with hours |
| Apps checked line | Apps with no usable list, and charges no rule can name |
| How often would this be wrong? | Both mistakes, counted on a second made-up firm |
| Reset sample data | Returns the page to the first visit |

## Why it is built this way

- **A name alone never decides.** The match uses the employee number, then a work address or former address, then a private address HR holds. A name, or an address two people have had, goes to the app's owner with both people shown.
- **The day ends where the person works.** `timing.py` uses Python's `zoneinfo`. On November 1, 2026 Denver changes its clocks; Calgary and Pune do not, under the pinned time zone data (`tzdata==2026.6`).
- **Closed means the app's own record says so.** A suspended Google account does not close an app with its own password. A record with no closing time reads "time not proven".
- **No list is not a clean list.** A missing list, a list from before the quarter ended and a list cut off at 100 rows count as not checked, in the first sentence.
- **It can be wrong, and says how often.** On the second firm, 13 leaver accounts outlived the last day. The widest choice found 8, missed 5, named 1 working person's account and sent 1 account to a person. Those cases are ours, so this shows the rules work as written, not how they would do in a real firm.

![The apps that were checked and the ones that were not](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forgotten-app-leaver-check/docs/detail.png)

## Who runs it this way

These addresses could not be opened while building. Their content was read from search results.

- Access ends at termination: [PCI DSS 8.2.5 and 8.2.6 as quoted by Microsoft](https://learn.microsoft.com/en-us/entra/standards/pci-requirement-8).
- Disable accounts on leaving, and keep a list of accounts: [CIS Safeguard 6.2](https://controls-assessment-specification.readthedocs.io/en/latest/control-6/control-6.2.html), [CIS Safeguard 5.1](https://controls-assessment-specification.readthedocs.io/en/latest/control-5/control-5.1.html).
- "Same day" is the made-up firm's own rule: [NIST PS-4](https://fedramp.gov/2026/reference/controls/personnel-security/) leaves the time limit to the organization.
- Review apps after someone leaves: [Google's steps](https://knowledge.workspace.google.com/admin/users/maintain-data-security-after-an-employee-leaves), [accessed apps](https://knowledge.workspace.google.com/admin/apps/control-which-apps-access-google-workspace-data).
- File shapes: [Directory API users](https://developers.google.com/workspace/admin/directory/reference/rest/v1/users), [token events](https://developers.google.com/workspace/admin/reports/v1/appendix/activity/token), [SCIM](https://www.rfc-editor.org/rfc/rfc7643), [zoneinfo](https://docs.python.org/3/library/zoneinfo.html).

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
- **Data:** `tools/make_firm.py` makes both firms from fixed seeds. The right answers are in `tools/`, outside the app. The Google admin log shape was written from memory.
- **Tests:** each planted case by name, the clock change, the yearly charge, unusable lists, and the same evidence file twice.
- **Assumptions:** card names and Google app names are mapped by a short table in `apps.py`.
- **Left out:** new starters, laptops, a review of everyone's rights and unused licences. The forgotten account tests the main duty: one owner for the whole list.
- **Main choice:** fixed rules, no AI model, so the same files give the same answer. A model guessing at names was the option not taken.
- **At ten times the size:** store imports in a database and run the check on a schedule, not on each request.
- **Staff data and law:** the demo holds only made-up people. A real firm would have notice duties in Alberta ([guidance](https://www.alberta.ca/personal-employee-information.aspx)) and India's data protection act, whose section 7 covers employment use ([text](https://www.indiacode.nic.in/bitstream/123456789/22037/2/a2023-22.pdf)). United States duties were not checked.
