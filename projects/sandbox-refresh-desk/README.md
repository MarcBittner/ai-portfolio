# Sandbox Refresh Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sandbox-refresh-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A county health department runs its case system in three copies: development, staging and
production. The copies drift apart, testers get locked out, and real patient details end up in a
test copy. This app refreshes a test copy safely, explains each sign-in problem and checks releases.

**Live demo: [sandbox-refresh-desk-demo.tanglement.dev](https://sandbox-refresh-desk-demo.tanglement.dev)**

All names, records and systems are invented.

![Three environments, with hand edits and unmasked records marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sandbox-refresh-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Refresh from production**. It is refused, because someone changed a validation rule by hand in staging.
2. Tick **discard hand edits** and press **Refresh from production** again. A list of steps appears, and the case names become "Test Person" with a number.
3. Open **Sign-in problems**. Three people are locked out. Press the button under each cause, four in all, until the page says **Everyone can sign in to this sandbox.**
4. Open **Release** and press **Deploy to staging**. Set **Approver** to **R. Okafor**, who wrote the change, and press **Approve and deploy to production**: it is blocked. Choose **D. Alvarez** and it goes through.
5. Open **Evidence** to read what happened, including the blocked release, and press **Download evidence.csv**.

## Screens

| Screen | What it does |
|---|---|
| Environments | Refreshes a sandbox, shows its case records, and marks settings that differ from git |
| Sign-in problems | Lists who is locked out of a sandbox, each cause, and a button to fix it |
| Release | Runs the checks for staging and production, and takes the approver |
| Evidence | Lists refreshes, access fixes, releases and blocked releases, with a CSV download |

## Why it is built this way

- **A refresh stops before it wipes out hand work.** It compares the sandbox with git first and names what would be lost. You can save the edit to git or choose to discard it. It watches five listed settings, not the case records.
- **Masking is checked after it runs.** The refresh stops if a production name, birth date or phone number is still there. Case number, condition, status and birth year stay as they were, and so do the staff names. A stop does not undo what was already copied.
- **A sign-in fix gives only what the work needs.** One request asked for administrator rights, and the fix assigns the investigator permission instead. The server accepts only a fix for a problem that is open. The list covers four known causes.
- **The author is refused as approver.** The server checks this, not just the page. There is no sign-in, though: the approver is picked from a list, and the app does not prove who picked it.

![A release blocked because the author tried to approve it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sandbox-refresh-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  C[Command line] --> O[Rules: refresh, sign-in, release]
  A --> O
  O --> S[State in memory, one copy per browser tab]
  O --> E[Evidence CSV]
  W[Example release workflow] -.calls.-> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML page, no build step |
| Server | Python 3.11, FastAPI |
| Data | In memory, no database |
| Command line | `python -m refreshdesk.cli`, with the same rules as the page |
| Tests | pytest |

## Run it

Needs Python 3.11. No database and no key.

```bash
cd projects/sandbox-refresh-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m refreshdesk.cli plan --sandbox staging   # what a refresh would overwrite
uvicorn refreshdesk.api:app --port 8080            # http://localhost:8080
```

`python -m refreshdesk.cli gate --target staging` prints the release checks and exits with 1 when one fails. On the sample data it does fail, as it should.

## Technical details

- **Privacy:** each browser tab gets its own copy of the sample data. The server keeps the newest 500 copies in memory and loses them on restart.
- **What a refresh does:** it copies settings, users and cases from production, masks the cases, turns off outbound messages, points the lab feed at a test address, puts back work saved in git, and restores the logins of listed testers.
- **Release checks:** staging needs no hand edits, a refresh in the last 30 days and masked records. Production needs no hand edits, staging first and a second person.
- **Evidence:** a refused refresh is not recorded, only a refused release is. Cells that start like a spreadsheet formula are made harmless in the CSV.
- **Workflow:** `src/refreshdesk/static/release.yml` is an example shown on the Release tab. This repository does not run it.
- **Tests:** they cover the refresh, masking, sign-in fixes, release checks, separate sessions, and that the workflow's commands match the command line.
- **Not included:** a link to a real case system or cloud account, sign-in and stored history. This is not a compliance control.
