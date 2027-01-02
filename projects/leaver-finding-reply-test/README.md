# How serious is a leaver who can still send money?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leaver-finding-reply-test.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An audit director has found two people who left and can still send money. The payments team has replied.
This page tests the reply against the records and writes the one page the audit committee will read.

**Live demo: [leaver-finding-reply-test.demo.tanglement.ai](https://leaver-finding-reply-test.demo.tanglement.ai)**

The company, people and records are made up. Nothing is connected to a real system.

![The committee page after a reply has been tested](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-finding-reply-test/docs/screenshot.png)

## Try it

1. Leave the first reply picked, “Neither account was used after the last day.”, and press **Test this reply**. The rating stays High. “Not used” is proven for the employee and cannot be proven for the contractor, whose log keeps 30 days while it is 45 days since the last day.
2. Pick “No large payout leaves without a manager's approval.” and press **Test this reply**. All 437 large payouts had a proper approver, so one account alone falls from 25,000 to 2,000 dollars a day. High becomes Medium.
3. Pick “We closed both accounts this morning.” and press **Test this reply**. It is true, and the finding stays open: “Closed today. Not yet proven fixed: test again after the next 20 people have left.”
4. Press **Download the working paper**, or **Print the page** for one sheet.

**Show me in 4 steps** walks the same path. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Reply and button | One of three replies, then one test |
| Committee page | Rating, what was found, why, cost, reply against records, owners and dates, scope |
| Working paper | A ZIP with every leaver and account, each source file and its SHA-256 |
| Folds | Rule, monthly payouts, log reach, three lists, rating table, practice cases, damaged records |

## Why it is built this way

- **The rating is about what could happen.** For each day, the code adds up what the leavers' open accounts could send together. One account that enters and another that approves count as a pair.
- **A second protection counts only if it always worked.** Every large payout needs an approver who is a manager, is not the sender, even through a second account, and was employed that day. The setting must be on every day. Large means the sender's total for the day, so many small payouts count too.
- **A short list is never a clean result.** The HR, contractor and sign-in lists are joined on the worker number. Row counts, round numbers, export dates and unknown accounts are checked first.
- **There is no AI in it.** The same records must give the same answer to the next auditor.

![The records against the reply, person by person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-finding-reply-test/docs/detail.png)

## How often it is wrong

72 practice cases: 24 situations, three replies each. An AI helper wrote the expected rating of each from the rating table and the situations, before the rules existed.

| Run | Matched | Too mild | Too harsh | Could not say |
|---|---|---|---|---|
| First | 45 | 0 | 0 | 27 |
| Now | 69 | 0 | 0 | 3 |

Between the runs, only the builder of the practice records changed: it left the contractor list empty when a situation named no contractor. The expected answers did not change. Later changes to the rules (how far back a sign-in log counts as reaching, and a check for a log that starts late) did not move the figures. The three left are a shared password, which the tool hands to a person.

Of 16 damaged sets of records, 14 were noticed, and none gave the answer that nobody has access. Not noticed: one leaver deleted from every list with the row counts changed to match, and a last day typed two months late.

## Who runs it this way

These public documents were opened while building.

- [NIST SP 800-53 catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json): disable a leaver's access within a time the organization sets (PS-4), separate duties (AC-5), judge likelihood and magnitude of harm (RA-3).
- [NIST Cybersecurity Framework 2.0](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/CSF/v2.0/json/NIST_CSF_v2.0_catalog.json): access permissions are managed, enforced and reviewed (PR.AA-05).

The way severity is judged leans on [PCAOB AS 2201](https://pcaobus.org/oversight/standards/auditing-standards/details/AS2201), a standard for external auditors that this internal team borrows from. In it, severity does not depend on whether a misstatement has occurred (.64), which is reply 1; weaknesses are judged together (.65), which is the pair of accounts; the total exposed counts (.66); and a second control only mitigates if it is precise enough to stop the harm (.68), which is reply 2.

The [Global Internal Audit Standards](https://www.theiia.org/globalassets/site/standards/globalinternalauditstandards_2024january9.pdf) ask for significance to be judged by likelihood and impact, with root causes found with management when possible (14.3), and for the final communication to name who is responsible, by when, and what management has already done (15.1), which is reply 3.

## Architecture

```mermaid
flowchart LR
  F[CSV exports] --> C[records.py] --> E[engine.py]
  T[rating_table.json] --> E
  E --> S[sheet.py] --> A[FastAPI] --> B[HTML page]
  E --> P[paper.py] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | CSV files, standard library |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/leaver-finding-reply-test
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn replytest.main:app --port 8080
```

## Technical details

- **Privacy:** nothing a visitor does is stored; the access log is off.
- **Measured:** one test under a second; under 100 MB of memory.
- **Data and tests:** made up by `tools/make_records.py` from a fixed seed; tests cover the rule, traps and damaged sets.
- **Limits:** the rating table is made up. The cause is probable until the owner agrees. An AI helper wrote the practice cases. Anyone on none of the three lists stays hidden. Exports are files here; a real audit draws them itself or watches.
- **Assumptions:** approval sends a payout; a leaver's approving account can approve for another leaver.
- **Left out:** other rules, uploads, your own reply, closing accounts, sign-in.
- **Main choice:** rate from the records, not a stored answer for each reply.
- **At ten times the size:** a database, with open access computed once per change.
- **Personal data:** real records hold staff names and sign-in times, so access limits, retention and privacy law apply.
- **First month in real use:** run it beside the manual test for one quarter. Agree the rating table with the audit committee before the first finding. Let a second auditor repeat one test from the working paper alone.
