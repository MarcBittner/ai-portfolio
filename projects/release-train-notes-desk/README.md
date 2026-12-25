# Release train notes desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-train-notes-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The person running a software release has to say what is ready, then tell customers and support
what changed. This board shows what is holding the release and writes the notes.

**Live demo: [release-train-notes-desk-demo.tanglement.dev](https://release-train-notes-desk-demo.tanglement.dev)**

The product, items and dates are invented.

![The board holding release 27.1 with its open items](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-train-notes-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Release 27.1 reads Hold, with 3 of 5 items not ready.
2. Press **Move to 27.2** on HUB-107, then on HUB-109.
3. Press **UX sign-off** on HUB-104. Release 27.1 reads Go.
4. Press **Publish release notes** under 27.1. You see the notes, a customer announcement, a support briefing and a stakeholder summary.
5. Press **Load sample draft**, then **Check draft**. It reports the moved item, the fix left out and the line with no item number.

## What it does

| Part | What it does |
|---|---|
| Item | Lists the items of each release with readiness and reasons |
| Stand-up: blockers, risks and sign-offs | Lists open blockers, risks and missing sign-offs of built items, for releases not yet published |
| Release notes and announcements for 27.1 | Builds four texts from the items in the release |
| Check a draft announcement for 27.1 | Compares a pasted draft with what is in the release |

## Why it is built this way

- **Readiness is worked out, not typed.** It follows build days, sign-offs, blockers and needed items. The limit: a needed item left behind in an earlier release is not checked.
- **The server refuses to publish a release that does not read Go.** The greyed button is a second guard. The limit: there is no sign-in, so it does not check who publishes.
- **Notes come from the release's own items.** A moved item drops out of the release it left. The limit: published notes are a saved copy, so an item moved in later is missing from them.
- **A draft is checked by plain code.** It looks for item numbers, and reports a line that starts with `-` or `*` and has none. The limit: other unnumbered text can pass, and the wording of a claim is not checked.

![A draft announcement with three problems reported](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-train-notes-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Release state in memory]
  A --> R[Readiness rules]
  A --> N[Notes builder]
  A --> D[Draft check]
  R --> S
  D --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | HTML, CSS and a short script |
| Data | Sample releases held in memory |
| AI | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/release-train-notes-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn relnotes.api:app --port 8044   # open http://127.0.0.1:8044
```

## Technical details

- **State:** held in memory and shared by visitors. A restart or **Reset sample data** brings the samples back.
- **Dates:** ship dates are set from the day the app started or was reset.
- **Sign-offs:** tests passed, UX sign-off, rollback plan and release note approved. An item has to be built before it can be signed off.
- **API:** the pages at `/docs` list the endpoints.
- **Not included:** sign-in, a database, a ticket tracker, sending messages and any AI model.
