# Copilot oversharing check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://copilot-oversharing-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A workplace Copilot answers from files a person can already open. One old sharing mistake can
turn a salary spreadsheet into an answer for the wrong person. This app shows what different
staff would get back, lists the mistakes behind it, and writes a script to fix them.

**Live demo: [copilot-oversharing-check-demo.tanglement.dev](https://copilot-oversharing-check-demo.tanglement.dev)**

The organisation, people and files are invented.

![A sales representative asking about salary bands, with the salary file flagged](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copilot-oversharing-check/docs/main.webp)

## Try it

1. Leave **Ask Copilot as** on the sales representative and **Question** on `What are the salary bands?`. Two files are marked "Should not see this", including the salary bands spreadsheet.
2. Press **Fix all High**. The same question now finds nothing that person can open, and the status line starts "Ready to pilot".
3. In **Ask Copilot as**, choose the HR manager. The salary file comes back, marked "Expected".
4. Press **Generate PowerShell** to read the commands for the fixes you made, then **Download .ps1** to save them.
5. Press **Reset tenant** to put the mistakes back.

## What it does

The app is one page with three numbered parts.

| Part | What it does |
|---|---|
| Ask as one of your staff | Pick a person and a question. Lists up to five matching files, why the person can open each, and whether they should see it |
| Fix what is overshared | A table of findings, ranked High, Medium or Low, each with a button that applies the fix in the demo |
| Hand the change to your administrator | Writes PnP PowerShell for the fixes you applied, to read or download |

A file counts as sensitive if it is labelled Confidential or Highly Confidential, holds a
detected card or insurance number, or has "salary" in its name. On a sensitive file the app
reports open access to all staff, anonymous links, outside guests who should not be there,
and a missing Confidential label. It also reports business records with no retention label,
sensitive or not.

## Why it is built this way

- **It checks permissions, not prompts.** Whether a person gets a file depends on the file's access list and the person's groups. The question only picks files by keyword. The limit: the demo models named groups, guests and an all-staff share. It flags an anonymous link on a sensitive file but does not use it when answering a question.
- **A card or insurance number needs a valid check digit.** A run of 9 digits, or 13 to 19, counts only if it passes the Luhn check. The limit: it finds digits separated by single spaces or hyphens, not dots, and can miss a number that runs into other digits or touches a letter.
- **It writes a script and does not run it.** The app has no connection to a real tenant, so an administrator reads each permission change before making it. The limit: the script has not been run against a real tenant, and you fill in the tenant id and label id.
- **Your fixes live in the open page.** The browser sends the list of fixes when it asks, checks findings or builds the script, and the server leaves the sample files unchanged. The limit: reloading the page clears your fixes.

![The findings table and the generated script](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copilot-oversharing-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|fixes, person, question| A[FastAPI app]
  A --> E[Rules engine]
  E --> T[Invented tenant held in code]
  E -->|findings, answers, PowerShell| A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Data | A Python module with 11 files, four people and five sites |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. From a clone of the repository:

```bash
cd projects/copilot-oversharing-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn oversharing.app:app --port 8080
```

Then open port 8080 on your own machine. The REST API is documented at `/docs`.

## Technical details

- **Search:** a keyword match over file names and text, filtered by each person's access. It stands in for Copilot's search, and no language model is called.
- **Input:** a question is limited to 200 characters.
- **Script:** the commands use PnP PowerShell. For sites that allow anonymous links, fixing a link or guest also adds a site setting change that needs a SharePoint admin.
- **Privacy:** the server code stores no questions or fixes.
- **Tests:** they cover what people can reach, the number detectors, that each finding produces a command, and unknown input.
- **Not included:** reading a live tenant, Purview policies, Teams and OneDrive content, and sign-in.
