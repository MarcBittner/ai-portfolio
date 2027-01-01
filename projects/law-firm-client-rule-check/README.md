# Which of a client's security rules can a law firm accept?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://law-firm-client-rule-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A client sends a law firm its security rules, and the firm has to say which ones it can keep. A promise
is only as good as the weakest supplier contract behind it. This app reads the client's Word file, holds
each rule against the firm's controls and its suppliers' contracts, and drafts the answer.

**Live demo: [law-firm-client-rule-check.demo.tanglement.ai](https://law-firm-client-rule-check.demo.tanglement.ai)**

The firm, client, suppliers, contracts, proof and figures are all made up.

![The answer to the client's rules with the open ones on top](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/law-firm-client-rule-check/docs/screenshot.png)

## Try it

1. Press **Check the rules**. The page reads "Not as written: 15 rules are met, 2 are not and 1 has proof that is too old".
2. Read rule 2.1. The firm's plan says 12 hours, but the line for hearing transcription reads "72 h supplier + 12 h firm = 84 h, limit 24 h: too late".
3. Untick **Hearing transcription** and press **Check again**. Rule 2.1 is met, and a "Before: ... Now: ..." line shows the move.
4. For each open line, check **Answer**, fill **Your name** and **Reason**, and press **Approve**. "Accept" cannot be chosen for a rule that is not met or whose proof is too old.
5. Press **Download the answer (Word)** and **Download the list of duties (CSV)**. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Which suppliers work on this client's cases | Six suppliers with a tick each. Backup cannot be taken off, since everything goes there |
| Result | One sentence, then each open rule with the client's words, the firm's control, dated proof and one reason |
| Answer to the client | One line per rule: accept, accept with a proposed wording, or cannot accept yet and by when. Nothing is sent |
| Suppliers by risk | Whom to call first, how many rules depend on each, and the next review due |
| How far to trust the reading | Counts from 60 test pairs of a rule and firm facts |

## Why it is built this way

- **The supplier starts the clock.** If the words count from discovery by anyone working for the firm, each ticked supplier's contract hours are added to the firm's 12. If they count from the firm's own discovery, only the 12 count.
- **Old proof is its own answer.** A report's age counts from the end of the period it covers, never from the day it was issued. A letter from a supplier's own managers never makes it newer.
- **A report-only sign-in policy counts for nothing.** The sign-in proof has the shape of a Microsoft Graph conditionalAccessPolicy. Only enforced policies count, and excluded accounts are named.
- **Doubt goes to a person.** An unknown subject, a second demand or a stray number sends the rule to "read this one yourself". It never counts as met.
- **The weak spot is shown.** On the 40 pairs the reader was built against, it is right 40 times. On 20 kept apart it is right 6 times, sends 14 to a person (12 of them it could have judged) calls 1 met that is not (a demand for keys that only the client controls) and 1 not met that belongs to a person.

![Hours until the client hears of a break-in, supplier by supplier](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/law-firm-client-rule-check/docs/detail.png)

No language model runs. The reader is code for rules of this kind.

## Who runs it this way

Public sources, opened on 1 January 2027:

- A law firm's [summary of the Association of Corporate Counsel's model security rules for outside counsel](https://www.jdsupra.com/legalnews/association-of-corporate-counsel-85436): notice within 24 hours of discovery, return and destruction, and counsel answers for its subcontractors.
- [CIS Controls v8.1, Control 15](https://cas.docs.cisecurity.org/en/latest/source/Controls15/): classify suppliers, put notice, encryption and disposal into their contracts, and reassess them annually at a minimum (15.5 is in implementation group 3).
- [16 CFR 314.4(f)](https://www.law.cornell.edu/cfr/text/16/314.4): a United States rule for financial institutions to choose, bind and assess suppliers. It is an example here and does not bind a law firm by itself.
- [Grant Thornton on bridge letters](https://www.grantthornton.co.uk/insights/how-bridge-letters-help-mind-the-gap-between-audit-periods/): they come from management, carry no auditor's test and weaken beyond three months.
- [Microsoft on SOC 2](https://learn.microsoft.com/en-us/compliance/regulatory/offering-soc-2): reports come out months after the period they cover, and bridge letters are self-attestations.
- [Microsoft Graph conditionalAccessPolicy](https://learn.microsoft.com/en-us/graph/api/resources/conditionalaccesspolicy?view=graph-rest-1.0): the export's form and its three states.

## Architecture

```mermaid
flowchart LR
  B[Plain HTML and JavaScript] --> A[FastAPI api.py]
  W[client-rules.docx] --> X[docx.py]
  X --> R[reader.py: rules as data]
  R --> J[judge.py]
  F[firm.json: controls, suppliers, proof] --> J
  J --> A
  A --> S[(SQLite: one row per visitor)]
  A --> O[answer.py: suppliers, Word, CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript with no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Word files | `zipfile` and `xml.etree` from the standard library |
| Data | JSON files for the made-up firm, SQLite for visitor state |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/law-firm-client-rule-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
DB_PATH=/tmp/clientrules/state.db python -m clientrules
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a random cookie, valid for one day, points to one row. A typed name and reason are stored there until reset, restart or 5000 newer visitors.
- **Limits:** name 60 characters, reason 300. Word files are capped, and no macro or link is followed. Nothing a visitor sends is run, and there is no upload.
- **Data:** the date is fixed at Monday, 4 January 2027. The client's file is written by `tools/make_rules_docx.py`.
- **Tests:** notice sums, old proof, report-only policies, approvals falling, and the written answer read back.
- **Assumptions:** suppliers' hours come from contracts and add up along the chain. The two emergency accounts are acceptable only because the client's rule allows them.
- **Left out:** uploading other contracts, sending mail, sign-in and a board of many clients. Each needs real data or accounts.
- **Main choice:** a pattern reader that gives up early. The option not taken is a language model, which would read more wordings but could not be checked line by line here.
- **At ten times the size:** rules and supplier facts would come from registers, results would be stored per client, and unseen wordings would need a better reader first.
- **Where data is held:** in the container's temporary folder. A typed real name is personal data, so a real firm would need a stated purpose, a retention period and access control.
- **No advice:** this is not legal advice, not an audit and not a claim of certification.
