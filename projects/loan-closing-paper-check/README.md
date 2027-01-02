# Loan closing paper check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://loan-closing-paper-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A deal lead raising a loan for a battery site needs to know what is still missing, and what is holding the closing day. This app checks the project's papers against each other and against the term sheet (the main terms of the loan), and writes one request to the company building the project.

**Live demo: [loan-closing-paper-check.demo.tanglement.ai](https://loan-closing-paper-check.demo.tanglement.ai)**

Made-up project, lender, people and figures. Nothing is mailed. Not legal or financial advice.

![The result: seven things to ask for, the choice of when to ask, and two figures](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-closing-paper-check/docs/screenshot.png)

## Try it

1. Press **Check the papers**. You read "7 things to ask for. Expected closing: May 14, 2027."
2. On the first item press **Show the pages**. The term sheet asks for 50 megawatts of grid connection. The amended grid agreement allows 40.
3. Under **When do we ask?** choose **B. One request right away**. The expected closing moves to April 9. Days from signed terms to closing fall from 111 to 85. Questions the client answered for nothing rise from 11 to 16.
4. Press **Approve this request as** the made-up deal lead. It is saved, not mailed. Press **Leave out** on any item and the approval is asked again.

**Take the tour (4 steps)** does the same. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Check | Lists missing, unsigned, mismatched and outdated papers |
| Request | One sentence per item, both pages marked |
| When do we ask? | Replays 24 made-up past deals three ways |
| What holds the closing up | Eight steps and the one that moves the day |
| Approve | Fits one exact text |
| How good is the check? | Counts errors on 60 generated folders |

## Why it is built this way

- **Quoted words before facts.** The reading step hands over values with the words they stand on. Code checks the words are on the named page, reads the value out again, and ignores old drafts. Three recorded answers are wrong on purpose and land in "For a person".
- **The closing day and the findings are worked out together.** Whether the site report is older than 180 days depends on the closing day, which depends on what is asked. Both run until the day stops moving, at most six rounds.
- **The longest step is not the one to fix.** Each past deal is recomputed as if a step took no time. The longest step takes 40 days, but removing it saves 10. The contracts step saves 27.
- **Both sides of asking early are shown.** Asking at once closes sooner but asks for things that would have come anyway.
- **Both kinds of error are counted.** The 60 folders include harder wordings, so the page shows misses and needless questions by kind.

![The term sheet and the grid amendment side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/loan-closing-paper-check/docs/detail.png)

## Who runs it this way

A public loan guarantee program writes the rule this app follows: [the lender must not close until all conditions are met](https://www.law.cornell.edu/cfr/text/7/5001.452), certifies each one, and may rely on reports of independent engineers. Energy loan guarantees likewise want every condition [satisfied or waived in writing before closing](https://www.law.cornell.edu/cfr/text/10/609.7). Looking at how work flows today before changing it is [value-stream mapping](https://www.lean.org/lexicon-terms/value-stream-mapping/).

Answers that carry the exact passage behind each claim, so a person can check them, are a documented product feature: [citations](https://platform.claude.com/docs/en/build-with-claude/citations.md), with page numbers for PDF files. The skill file follows the documented [skill format](https://code.claude.com/docs/en/skills.md). None of these pages says how many days a step takes or when to ask. The checks, the three ways of asking and all day counts are this demo's own.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[server.py]
  S --> R[reading.py: recorded answers]
  R --> C[rules.py: verify and compare]
  H[history.py: 24 made-up deals] --> Q[(SQLite: steps.sql)]
  C <--> T[schedule.py: closing day and replay]
  H --> T
  Q --> T
  T --> S
  M[measure.py: 60 folders] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| Server | Python 3.11 standard library, `http.server` with threads |
| Data | Text files, and `sqlite3` in memory for the step sums |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

The reading answers were recorded for this demo, and no model is called. The reading step is one small interface; it has not run with a real model.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/loan-closing-paper-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m closingcheck
```

Then open http://localhost:8080.

To check a folder of text papers (`term-sheet.txt` and one file per paper, named as in `src/closingcheck/data/papers`):

```bash
python -m closingcheck check src/closingcheck/data/papers --today 2027-01-04
```

This command reads by fixed text patterns. It exits with 1 when there is something to ask. In Claude Code, open the project folder and ask to check a folder of closing papers; the skill in `.claude/skills/check-closing-papers` runs it.

## Technical details

- **Privacy:** a cookie holds a random id. Choices live in memory, for at most 200 visitors. Visitors type no text.
- **Limits:** text files only, no scans. Fixed patterns fail on wording they were not written for.
- **Data:** the papers are invented; the past deals and folders come from generators with fixed seeds.
- **Tests:** answer key, harmless look-alikes, closing rounds, approval, two visitors.
- **Assumptions:** listed on the page and in `assumptions.py`, each with a reason.
- **Left out:** sign-in, mail, scans, many deals, loan pricing.
- **Main choice:** code decides and counts, and a reader only quotes. Not taken: letting a model judge whether papers agree.
- **At ten times the size:** store deals and approvals in a database, and replay in a background job.
- **Data and duties:** here nothing personal is stored beyond memory. Real loan papers would bring confidentiality terms and data protection duties for the signers' names.
