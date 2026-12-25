# Identity Drift Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://identity-drift-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company writes down who may sign in to what, but people still change it by hand in admin screens.
This app shows what no longer matches, drafts the fix and collects the proof an auditor asks for.

**Live demo: [identity-drift-review-desk-demo.tanglement.dev](https://identity-drift-review-desk-demo.tanglement.dev)**

All people, settings and events are invented.

![Differences between the written settings and the live ones, with a drafted change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-drift-review-desk/docs/main.webp)

## Try it

1. On **1. Code vs. live**, choose **Revert live to code** for the raj.patel row and **Adopt into code** for github-signon factor mode.
2. Press **Build pull request**. It shows a Terraform diff, one live setting to restore and a second reviewer required.
3. Open **2. Joiners, movers, leavers**, pick the dana.cole leaver and press **Check nothing is left open**. Two manual steps are open. Tick both and press it again.
4. Open **3. Quarterly access review**. As sofia.marek, press **Revoke** on every row. Your own row is refused, so switch **Reviewing as** to omar.haddad for it.
5. Press **Produce auditor evidence**. You get the removals, a fingerprint of the reviewed list and a CSV.

## Screens

| Screen | What it does |
|---|---|
| 1. Code vs. live | Lists five differences and builds a pull request text from your choices, with a diff for adopted ones |
| 2. Joiners, movers, leavers | Lists the account steps for three events, with a check for manual ones not yet ticked |
| 3. Quarterly access review | Records keep or revoke per row and produces the evidence |

## Why it is built this way

- **The expected state comes from the Terraform files.** The server reads them with a Terraform parser. The limit: it misses a group member listed in code but absent live, and does not compare Opal reviewer groups.
- **The diff is read back.** The edited files are parsed again to check that adopted differences went and reverted ones remain. The limit: nothing runs Terraform.
- **Loosening a control is marked.** Adopting such a change asks for a second reviewer. The limit: the mark is a label, and nothing enforces it.
- **A review is checked before evidence is produced.** Missing rows, self certification and keeping access flagged for more than being privileged without a reason are refused. The limit: the reviewer is picked from a list, with no sign-in.

![The leaver steps and the auditor evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-drift-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Terraform files] --> C[Comparison in core.py]
  L[Invented live data] --> C
  C --> P[Pull request text and diff]
  L --> E[Event steps and review]
  T --> E
  E --> V[Evidence CSV]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Parsing | python-hcl2 for the Terraform files |
| Screen | One HTML page with its own script, no framework |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn idrd.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **State:** the server stores no decisions. They live in the browser, and reloading clears them.
- **Privacy:** there is no sign-in and no real person in the data.
- **Terraform:** the Okta blocks use Okta provider resource names. The Opal blocks are a simplified shape.
- **Connections:** the app does not connect to Okta or Opal, and account steps are lists, not actions.
- **Tests:** they cover adopting each difference, pull request output, event steps, review refusals and evidence.
- **Not included:** real connectors, a Terraform plan and stored review history.
