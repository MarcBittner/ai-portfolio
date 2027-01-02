# Which payments explain the difference between bank and books

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bank-books-difference-finder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

For whoever runs a shop's monthly comparison of the bank's payments with its own books. The app names the payments behind the difference and says what to do about each. A total right to the cent can still name the wrong one.

**Live demo: [bank-books-difference-finder.demo.tanglement.ai](https://bank-books-difference-finder.demo.tanglement.ai)**

The shop, its bank, suppliers and amounts are made up.

![The December result: one sentence and the payments that explain it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-books-difference-finder/docs/screenshot.png)

## Try it

1. Press **Read the day first and run again**. You see one sentence with the difference and a list. It names check 2038 as not cashed, which is wrong.
2. Read the line under the list. It counts payments paired with the wrong line.
3. Under **Pair a payment in the books with a line at the bank when**, pick rule 3 and press **Run again**. The total stays. The list now names check 2041, and a line above it says that 2038 was wrong.
4. Pick rule 4 and press **Run again**. Each day's card sales pair with one bank line.

**Reset sample data** brings back the first visit. **Show me how** walks through the page.

## What it does

| Part | What it does |
|---|---|
| Last night's run | Says why it stopped |
| Rule menu | Four ways to pair |
| List | Causes: not cashed, not entered, entered wrongly, choose, not explained |
| The sum | Corrected bank against corrected books |
| How the run went | Six steps with rows, time and SQL |

## Why it is built this way

- **Equal amounts are the trap.** Checks 2038 and 2041 are both $1,250.00 and only 2038 was cashed. Pairing by nearest day picks 2041.
- **No payment counts twice.** Each round uses `row_number()` and `rank()` and pairs only classes that are each other's single nearest candidate. Rounds repeat until nothing is added.
- **It does not choose for you.** Two $320.00 payments have an equal claim to one bank line, so both are listed. The total is the same either way.
- **The file is checked first.** Every date exists and lies in the month, and the balances add up. Read month first, many December lines give no date and others silently become another month.
- **The repair is a setting.** One table holds each account's order of day and month and its start date. A second account, still month first, passes the same step untouched. That is the reusable part.

![The stopped run and its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-books-difference-finder/docs/detail.png)

## How often each rule is right

Counted against the answer key written with the data. "Open" means a book entry left unpaired although its bank line exists.

| Rule | December open | December wrong | November open | November wrong |
|---|---|---|---|---|
| 1 | 390 | 1 | 367 | 1 |
| 2 | 125 | 8 | 116 | 5 |
| 3 | 80 | 0 | 80 | 0 |
| 4 | 0 | 0 | 0 | 0 |

November has another seed, suppliers and amount range. No rule was changed after counting it. It is a weak test: the same generator planted the same kinds of trouble, with the same fixed amounts. Under rule 4 it leaves two $320.00 payments, to Bluefin Ice and Copper Kettle Coffee, for a person, and check 5301 for $285.75, taken twice, as not explained. Real months will not look like this.

## Who runs it this way

References for the design, read on January 1, 2027.

- [New York State bank reconciliations](https://www.osc.ny.gov/state-agencies/gfo/chapter-xiv/xiv4c-bank-account-reporting-and-reconciliations): state agencies "must perform monthly bank reconciliations", and differences come from, among others, outstanding checks, unrecorded bank charges and recording errors.
- [California's manual](https://www.dgs.ca.gov/Resources/SAM/TOC/7900/7923): the reconciliation must "identify and describe each reconciling item", and outstanding checks are listed with number, date and amount.
- [Business Central](https://learn.microsoft.com/en-us/dynamics365/business-central/bank-how-reconcile-bank-accounts-separately): its automatic matching has a date tolerance in days, where 0 searches the same day only. Rules 1 and 2 copy that one setting, not the whole product, which also matches one line to several entries by hand.
- [SQLite window functions](https://sqlite.org/windowfunctions.html) and [date functions](https://sqlite.org/lang_datefunc.html). Tried here: `date('2026-02-31')` answers March 3, so a date counts only if it comes back unchanged.

## The same steps in Alteryx Designer

This is a plan made from the help pages. The demo was written in SQL.

| Step | Tool | Why |
|---|---|---|
| Read dates | [DateTimeParse](https://help.alteryx.com/designer/current/en/functions/datetime-functions.html) in a [standard macro](https://help.alteryx.com/designer/current/en/apps-and-macros/macros.html), bank as parameter | A text that does not fit gives Null |
| Check | [Test tool](https://help.alteryx.com/designer/current/en/tools/developer/test-tool.html), [cancel on error](https://help.alteryx.com/designer/current/en/workflows/workflow-configuration.html) | Stops before pairing; it must also test the month |
| Pair | [Join tool](https://help.alteryx.com/designer/current/en/tools/join/join-tool.html) | L and R outputs hold what found no partner |

## Architecture

```mermaid
flowchart LR
  B[One page] --> S[server.py] --> E[engine.py]
  F[Bank and books CSV] --> E
  E --> Q[six .sql files in SQLite memory]
  E --> R[(stored results)]
```

## Stack

| Layer | Choice |
|---|---|
| Work | SQL in the SQLite that comes with Python, money in whole cents |
| Server | Python 3.11 standard library |
| Page | One HTML file with plain JavaScript |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/bank-books-difference-finder
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m bankbooks
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server takes a month, repair yes or no, and a rule. No uploads.
- **Reruns:** one transaction per run, keyed by both files, settings and rule. A stopped or broken run stores nothing.
- **Speed:** 50,000 bank lines pair in 0.95 s with the index on amount and day and 0.80 s without (4 virtual cores, Xeon 2.10 GHz, SQLite 3.45.1; `tests/speed.py`). SQLite builds temporary indexes itself, so ours gains nothing.
- **Data:** `generate.py` writes about 400 bank lines and 460 entries per month from fixed seeds.
- **Assumption:** each month opens with equal balances and nothing outstanding.
- **Left out:** uploads, editing entries, schedules, sign-in and a language model.
- **Main choice:** nearest-first rounds that stop at ties. Not taken: a best overall assignment, which would hide ties.
- **Ten times larger:** time the rounds again and keep results in a database server.
- **People's data:** none here. A real bank file names payees, so it stays in the shop's systems under its privacy and record-keeping duties.
