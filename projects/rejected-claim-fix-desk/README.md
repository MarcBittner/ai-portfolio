# Which rejected medical bills may an assistant fix alone?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rejected-claim-fix-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

Insurers send hospital bills back with a mistake in them. An assistant can draft the repair. This page helps the person who leads automation decide, for each of six kinds of mistake, whether a person must still look.

**Live demo: [rejected-claim-fix-desk-demo.tanglement.dev](https://rejected-claim-fix-desk-demo.tanglement.dev)**

Hospitals, insurers, patients, bills, people, times, amounts, procedure codes and the trial history are made up.

![The answer on top and the six kinds of mistake](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rejected-claim-fix-desk/docs/screenshot.png)

## Try it

1. Press **Check the six kinds**. The top line says two kinds can go out without a person, saving 31 hours a week, and how many wrong bills come with it.
2. The open row shows a bill where a colleague typed "just add 59". It goes to a person.
3. Open the member number row. Set **Who checks these repairs?** to **A person checks each one** (one kind, 16 hours), then **A person checks one in ten**.
4. Open the two-procedure row and choose **Nobody**. It is refused, with the reason.

**Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Top line | Kinds that go out unchecked, hours saved, wrong bills a week |
| Six rows | Trial result, answer, hours and cost |
| Open row | Net hours, one bill, the marked words, the rule, **Copy the repair** |
| **How often is this right?** | The checks and the rule, each counted |
| **What is assumed (made up)** | Minutes, wage, model price |

## How the AI is kept honest

- **No repair without support.** The quote must stand in the record letter by letter, for this patient and day, with the new value in it. Only one field may change. A typed message is never evidence.
- **What code cannot read stays with a person.** A quote can exist without meaning a separate procedure, so that kind is never sent alone, despite 1 wrong of 305.
- **Enough proof first.** The one-sided 95 percent upper limit (Clopper-Pearson) of wrong repairs must be under 2 in 100. The tests held that line before the trial data was made. 0 wrong of 64 is too few.
- **Hours are net** of checking, redoing wrong ones and bills passed to a person.
- **Misses are shown.** The rule let 0 of 500 bad simulated kinds go and held back 221 of 500 good ones. The checks let 0 of 24 traps through and held 0 of 36 good repairs. The model itself refused all 24 traps, so only hand-made tests show the checks catching a wrong repair.

![One bill that did not get through, with the words marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rejected-claim-fix-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[One page] -->|choices| A[app.py]
  A --> R[report.py]
  R --> C[checks.py] --> D[60 bills and recorded answers]
  R --> S[(SQLite: made-up trial)]
  R --> L[rule.py and stats.py]
  R --> M[mask.py]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library (`http.server`) |
| Data | SQLite in memory, queries in `src/claimfix/sql/` |
| Page | HTML, CSS and JavaScript, no build step |
| Model | Claude, answers recorded once with `model/record.py`, prompts and answers kept as files |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/rejected-claim-fix-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m claimfix.app
```

Then open http://localhost:8080.

## Who runs it this way

These pages could not be opened from the build machine. The facts were read in web search excerpts only.

- [X12 status codes](https://x12.org/codes/claim-status-codes), [category codes](https://x12.org/codes/claim-status-category-codes): the numbers shown with each bill.
- [Medicare booklet](https://www.cms.gov/files/document/mln1783722-proper-use-modifiers-59-xe-xp-xs-xu.pdf): the record must support a separate procedure.
- [Fraud and abuse laws](https://oig.hhs.gov/compliance/physician-education/fraud-abuse-laws/): reckless disregard is enough for liability.
- [NIST handbook](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm): exact binomial limits.
- [Rule of three](https://en.wikipedia.org/wiki/Rule_of_three_(statistics)): no event in n cases still allows about 3 in n.

## Technical details

- **Privacy:** names, birth dates and member numbers are covered by the server, except characters a repair is about.
- **Limits:** request bodies of 2,000 bytes; no sign-in, upload or file written.
- **Tests:** 30 more bills, written by another prompt, ran once after the checks were fixed.
- **Assumptions:** trial counts were chosen so the rule matters; "turned bad" means 5 wrong in 100.
- **Left out:** live model calls, sending, appeals, charts.
- **Choice:** recorded answers, not a live model, so every visitor sees the same text.
- **Ten times the size:** a real database, limits recounted weekly.
- **Real patient data:** stays in the hospital's systems, under HIPAA, with a supplier agreement.
