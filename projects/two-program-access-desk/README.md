# One access desk for two merged companies

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-program-access-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Two companies merged, and one IT person now has two security audit programs, two sets of accounts and leavers who can still sign in. This app reviews access once, offboards once, and gives each auditor evidence under their own numbers.

**Live demo: [two-program-access-desk.demo.tanglement.ai](https://two-program-access-desk.demo.tanglement.ai)**

All the data is invented.

![The access desk with sample data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-program-access-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top shows 6 accounts still on for people who left, 18 accounts not yet reviewed and 6 of 7 controls with exceptions.
2. Under Offboarding, press **Offboard** for Elif Aydin. The Google Workspace account is suspended, the help desk seat is removed and the Mac is locked. The vendor portal says it needs a person.
3. Under **Quarterly access review**, find Elif Aydin's **Vendor portal** row. Type what you did in the reason box and press **Remove**.
4. Under **Controls, both programs**, on **Leavers lose access**, type a plan, press **Raise finding**, then **Verify fix**. It refuses because 3 accounts are still on. Press **Offboard** for Ben Vale, then **Verify fix** again. The finding shows as closed and verified.
5. Press **Download Tidewater pack**. The file lists each control by its Tidewater number, with its result and recorded actions.

## What it does

- **Offboarding**: one press covers a leaver's accounts in both companies and their Mac.
- **Quarterly access review**: keep or remove each account, with flags for a leaver, no second factor, an admin role with no approval, or over 90 days unused.
- **Controls, both programs**: seven checks, each with a number in both companies' programs.
- **Audit evidence**: a log of actions and a download for each company.

## Why it is built this way

- **One action serves both audits.** It is stored once with shared control tags, and each download renames the tags to that company's own numbers. Limit: the mapping is a fixed table in the code.
- **Results come from the records, not from ticks.** Account and Mac checks are worked out from the current data, and a finding does not close while its check fails. Limit: a closed finding stays closed if the check fails again, and policy and training lists are fixed sample data.
- **Risky keeps need a reason.** A flagged account cannot be kept without one, and an account of a person marked as leaving cannot be kept at all. Limit: any text counts as a reason.
- **Manual work stays manual.** Offboarding does not mark the vendor portal as removed; a person removes it and writes what they did. Limit: the app cannot check that they did.

![Controls and findings after offboarding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-program-access-desk/docs/after.webp)

Running offboarding again skips the finished account and Mac steps and adds no second record of them.

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> Api[FastAPI routes]
  Api --> Desk[Rules in core.py]
  Seed[Sample data] --> Desk
  Desk --> Log[Action log in memory]
  Desk --> Checks[Seven control checks]
  Log --> Pack[Evidence download]
  Checks --> Pack
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Input shapes | Pydantic |
| Page | HTML, CSS and script with no build step |
| Storage | process memory only |

## Run it

You need Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn access_desk.api:app --port 8080
```

Then open the local address on port 8080.

## Technical details

**Privacy.** The people, companies and accounts are made up. No sign-in is asked and nothing is sent to another service by the server.

**Limits.** The app's date is fixed at 2026-12-21. Offboarding changes the sample records only. A locked Mac drops out of the laptop check, encrypted or not. The state is shared by all visitors and resets on restart.

**Data.** Eight people, 18 accounts and eight Macs are written in `seed.py`.

**Tests.** `pytest -q` covers offboarding, the keep and remove rules, finding closure, both downloads and the API.

**Not included.** No connection to Google Workspace, other services or device management, and no stored history.
