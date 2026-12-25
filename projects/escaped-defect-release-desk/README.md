# Escaped defect release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://escaped-defect-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that ships a digital protection product has to know whether members will still be protected
after a release. This app picks the tests to run, holds the release when a serious reported problem
in changed code has no new test, and drafts that test from the reports.

**Live demo: [escaped-defect-release-desk-demo.tanglement.dev](https://escaped-defect-release-desk-demo.tanglement.dev)**

All releases, tests, tickets, reports and history are invented.

![The release gate holding a release, with the unmet criterion named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/escaped-defect-release-desk/docs/main.webp)

## Try it

1. On **Release gate**, the first release candidate shows **HOLD**. One criterion is not met and names the report group S-C-201.
2. Press **Member signals** and find the Sev 2 Android app group. Press **Draft regression test**, then open **Exactly what was sent**. The email address and phone number have been replaced.
3. Press **Approve into suite**. A pytest skeleton for the new test appears.
4. Press **Release gate**. The release is now **GO**, and RG-C-201 is under **Tests to run** with the reason "escaped defect".
5. Drag **Test time budget** down to 20. The release goes back to **HOLD**, and the table lists the critical member paths that were cut. Press **Reset** to drop the approved test.

## Screens

| Screen | What it does |
|---|---|
| Release gate | Pick a release and a time budget. Shows GO or HOLD, four release criteria, risk for changed or reported components, and the tests run and not run, with a reason for each |
| Member signals | Tickets and crash reports in groups, with severity, support tier, response target, any older test that matched, and the draft and review buttons |
| Quality metrics | Past releases (escaped defects, regressions, rollbacks, hours to triage), open groups past target, and coverage by component |

## How the AI is kept honest

- **A draft joins the suite only after an approve request.** Approving without a draft is refused, and **Reject** drops the draft. Limit: there is no sign in, so the app does not check who is approving.
- **Pattern rules replace the email addresses and phone numbers in the sample reports.** Report texts pass through them before they are shown or sent to a model. Limit: other forms can get through, such as a short number or one split by slashes.
- **The draft lines from a model are checked before use.** A draft is refused if it has digits that were not sent, if its THEN line has a listed failure word, or if it shares fewer than three longer words with the text sent. A template takes its place and says why. Limit: a number written as words passes, and a reply in an unexpected JSON shape can end in a server error.
- **The wording of a draft does not decide GO or HOLD.** Ordinary code looks at which tests are approved and fit the time budget. Limit: approving a vague draft clears the criterion as well as a precise one would.
- **The grouping is scored against hand labels, and it misses.** On the 16 reports it shows 100% precision and 78% recall. One ticket uses different words for the same fault and is left alone. Limit: the labels were written together with the data.

![A drafted test with its checks and the approve button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/escaped-defect-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Redact and group reports]
  R --> G[Test selection and release criteria]
  R -->|redacted reports| M[Language model, optional]
  M --> C[Draft checks]
  R --> T[Template]
  C --> P[Person approves]
  T --> P
  P --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | one HTML file with an inline script |
| AI | a chat completions server at the base address in `LLM_GATEWAY_URL`, with a template fallback |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn releasedesk.api:app --app-dir src --port 8080
```

To draft with a model, set `LLM_GATEWAY_URL` to the server's base address before the last command. The request carries no key and no model name.

## Technical details

- **Selection order:** tests sort by these in turn: critical or approved, on a changed component, not flaky, higher risk. A test that is critical, approved or on a changed component is added if it still fits the budget. Others are left out.
- **Risk:** impact weight times the sum of changed lines (per hundred, at most four) and half the number of member reports.
- **Grouping:** word weighting and cosine similarity between reports on the same component. No model.
- **Severity:** fixed phrase rules. A report group that matches none of them gets the lowest severity, so a person still has to read the list.
- **State:** drafts and approved tests are held in memory for each visitor cookie, for at most 300 visitors. Drafting is capped for each visitor cookie, and **Reset** does not lift the cap. A restart clears everything.
- **Not included:** running the tests, fixing the defect, real ticket or crash feeds, and sign in.
