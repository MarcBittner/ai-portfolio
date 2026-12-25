# Vulnerability fix desk for a forms and eSignature service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://form-platform-vuln-fix-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A security engineer has four serious holes open in a product that holds customers' forms and
signed documents, and each needs a fix that someone can review. This app runs the attack against
the code, shows the change, and runs checks before it can be approved.

**Live demo: [form-platform-vuln-fix-desk-demo.tanglement.dev](https://form-platform-vuln-fix-desk-demo.tanglement.dev)**

The two customers, their records and the code under attack are invented.

![The triage queue and two forged callbacks succeeding against the current code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/form-platform-vuln-fix-desk/docs/main.webp)

## Try it

1. In **1. Triage queue**, press **Work it** on VULN-104. Two forged signing callbacks mark a document as signed and show **FAIL**.
2. Press **Quick patch**, type a **Reviewer name** and press **Approve**. It is refused: a made-up signature still works and the scanner still objects.
3. Press **Proposed fix**, then **Approve**. Both attacks are blocked and the result reads "approved, ready to merge".
4. In **3. Security tooling**, choose SEC001 and esign, type "header name, not a secret" in **Reason (required)** and press **Add suppression**. The finding shows as suppressed.
5. Untick NET001, then press **Scan and score**. One labelled weakness is now missed.

## What it does

| Part | What it does |
|---|---|
| Triage queue | Four findings ordered by a score of severity, who can exploit it and what is at risk, with owner and due time |
| Fix and review | Current code, a quick patch and a proposed fix, each attacked; the two changes have a diff |
| Review by the engineering team | Approve, or request changes with a comment, under a reviewer name |
| Security tooling | Scanner rules, block level, suppressions, and a score on labelled snippets |

## Why it is built this way

- **Attacks are run, not described.** Each request calls the chosen version of the module; the database is in memory and DNS and HTTP are fakes. Only the listed requests are tried. The proposed webhook fix passes them but does not pin the checked address for the send, so a DNS answer that changes could get past it.
- **The gate checks three things before approval.** The listed attacks must be blocked, the legitimate request must still work, and the scanner must report no blocking finding. There is one legitimate request per finding, so other breakage can slip through.
- **Turning scanner rules off leaves the attacks in place.** With all rules off, the quick patches are still refused. The settings come from your own browser, so they can switch the scanner check off.
- **A suppression expires.** It counts only with a reason of at least fifteen characters, outer spaces not counted, and an end date from today to 90 days out. It lives in the open page and is lost on reload.
- **The scanner is small and its errors are shown.** On twelve labelled snippets it catches six weaknesses, raises one false alarm and misses none. It reads names and code shapes, so a query built in a variable first is not seen. At the medium block level it also blocks the proposed signature fix, over a header name.

![The quick patch refused because a forged signature still works](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/form-platform-vuln-fix-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> C[core.py: queue, gate, review]
  C --> P[probes.py: attacks and legitimate requests]
  P --> V[before, quick, after modules]
  P --> D[(SQLite in memory)]
  C --> S[scanner.py: Python syntax tree rules]
  C --> K[corpus.py: labelled snippets]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory |
| Page | One HTML file with inline script |
| Scanner | The standard library `ast` module |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/form-platform-vuln-fix-desk
./run.sh setup
./run.sh test
./run.sh serve
```

The app is then on port 8080. Set `PORT` to change it.

## Technical details

- **No model:** nothing here calls an AI service. The findings, patches and fixes are written by hand.
- **Privacy:** the server keeps no reviews or settings between requests. The reviewer name is free text, with no sign-in.
- **Where the diffs come from:** the `before`, `quick` and `after` folders hold three versions of each module.
- **Limits:** "ready to merge" is a label; nothing is merged and no repository is touched. Due times are shown but not tracked.
- **Data:** two tenants, four submissions and one document, built fresh for each request that uses the database.
- **Not included:** a commercial scanner, cloud controls, and saved history.
