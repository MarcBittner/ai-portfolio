# HR Sync Lockout Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hr-sync-lockout-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

HR data is about to open and close staff accounts by itself. The first run is the dangerous one: old records do not
line up, and people lose access they need. This app shows the head of IT who that would hit, helps
to settle each case, runs the sync, and guards the nights after.

**Live demo: [hr-sync-lockout-check-demo.tanglement.dev](https://hr-sync-lockout-check-demo.tanglement.dev)**

The company, its people, accounts and tickets are invented.

![The dry run says not to switch the sync on yet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hr-sync-lockout-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The first sync would lock out 11 accounts still in use. Press **Use these rules**. The number falls to 8, but Priya Nair is new on the list: her account carries a leaver's employee number.
2. Open **Maya Lindqvist** and press **What do the tickets say?** A ticket explains her new last name. Press **Same person as Maya Okafor (E1022)**.
3. Press **Hold all that are left**, then **Go to the first sync**. Tick **Let the directory go silent after 3 changes** and press **Run first sync**. It stops with one change that got no answer.
4. Press **Read back and resume**. The lost change had already happened, so it is not sent again. All 11 changes are read back.
5. Press **Go to the nights after**, then **HR file arrives cut off**. The brake holds: 9 accounts would close, 8 of them only because the Support rows are gone. Press **Close only those HR marks as left**.

## Screens

| Screen | What it does |
|---|---|
| Dry run | The verdict, the accounts to decide, six rule sets side by side, the planned changes and a CSV record |
| First sync | Carries out the plan on a simulated directory, change by change, and resumes after a silence |
| Nights after | Tests the brake with a cut-off file, a normal night or your own file, and undoes a bad night |
| Your files | Takes your HR export, directory export and tickets as CSV |

## How the AI is kept honest

- **The model reads tickets and decides nothing.** It gets the tickets that name one account, and suggests what that account is. A person presses the button. The match, the plan and the brake are plain rules.
- **A quote must be in the ticket, word for word.** So must an end date, and the ticket must be about that account. Otherwise the answer is dropped and the page says why. The limit: a true quote can still be read wrongly.
- **It works without a model.** With no gateway, or one that fails, fixed word rules read the tickets. The page says which one answered.
- **Doubt goes to a person.** A tie counts as proven when number, address and name agree strongly enough and no other person comes close. Namesakes are both shown. The limit: wrong data that agrees with itself looks proven.

![The brake stops a night when a department is missing from the HR file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hr-sync-lockout-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser tab keeps files and decisions] -->|JSON| A[FastAPI]
  A --> P[Who owns each account]
  P --> C[Dry run under six rule sets]
  C --> R[Run, read back, resume]
  R --> D[(Simulated SCIM directory)]
  R --> N[Night run with brake and undo]
  A --> T[Ticket reader] -.-> M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI |
| Page | HTML, CSS and JavaScript, no build step |
| Model | Optional: a gateway that answers `/v1/chat/completions`, called with `httpx` |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests
pytest -q
uvicorn hrsync.main:app --port 8080
```

## Technical details

- **Privacy:** files travel with each request and the server stores none of them. The tab keeps them for a reload. With a model connected, the facts and tickets of the account you ask about go to that gateway.
- **Rules modelled:** match by work email, by employee number, or by number and then email. An account with no HR row is closed or left open. When two HR rows fit one account, the later row wins. Real connectors differ.
- **Nights:** an account that contradictory HR rows would close is left alone and named. So is a kept account whose owner has left. The brake counts the rest.
- **Scoring:** employee number 3 points, address or alias 3, full name 2, part of the name 1, same start day and department 1. Proven: 4 points and 2 ahead of the next person.
- **Files:** up to 5,000 rows or 2 MB each. An unreadable row is refused with its line number. The last day counts as worked. Time zones are not handled.
- **In use** means a sign-in within 30 days, or no sign-in date.
- **Settings:** `LLM_GATEWAY_URL`, and optionally `LLM_MODEL` and `LLM_API_KEY`.
- **Tests:** the counts for the six rule sets were worked out by hand first. On random companies, a run with all doubts held must finish, survive a silence, and leave no change over.
- **Not included:** connections to an HR system or directory, sign-in, groups, licences, and access inside each app.
