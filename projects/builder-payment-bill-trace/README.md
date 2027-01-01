# Which part of a builder's payment must wait

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://builder-payment-bill-trace.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude Sonnet 5.6](https://img.shields.io/badge/Claude-Sonnet_5.6-D97757)

A builder asks for the next payment of a construction loan. The papers agree with each other, yet one bill was already paid for another house. This tool follows every dollar back to a bill.

**Live demo: [builder-payment-bill-trace.demo.tanglement.ai](https://builder-payment-bill-trace.demo.tanglement.ai)**

The builder, houses, tradespeople, loans and figures are made up.

![Five budget lines, the plumbing held, and the two bills side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/builder-payment-bill-trace/docs/screenshot.png)

## Try it

1. Press **Check this request**. You read: pay $53,730 of the $70,335 asked for, hold the plumbing, paid on June 12 for the other house. Press any figure to see its words in the paper.
2. Scroll to **The two bills side by side**. The dates, work lines and amounts are marked as equal. Only the address differs.
3. Under **What does the builder send for the plumbing?**, choose **The same bill with a new number** and press **Check this paper**. It stays held: new number, same work. **A friendly letter** is also held. **The right bill, for this house** moves the sum to $70,335.
4. Press **Approve the four lines** (the label counts the lines marked pay). The sum is released on paper. No bank is connected. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Checks | Work paid before on either house, address, each bill dollar once, inspector, waiver, money left |
| Approval | A person approves the lines marked pay; the record is only added to |
| 40 requests | Runs the tool and a plain worksheet and shows misses |

## How the AI is kept honest

- **The model only reads.** Every sum, comparison and verdict is code in `checks.py`. A bill that says "pay at once" changes nothing.
- **Quotes are checked letter by letter.** The words must be in the paper, the value must match them, and a bill's lines must add up. A failed paper is read once more with the reason, then goes to a person. There is no third reading.
- **The readings are recorded.** A Claude model (Claude Sonnet 5.6) read each paper once, seeing only the prompt, that paper and the schema. The page says so. No model runs when you use it.
- **The database refuses writes.** Reader, approver and release step use separate SQLite connections with `set_authorizer`. The reader can write findings and record entries, nothing else. A trigger rejects a release without an approval of that version and those lines. This guards against our own code and a misled model, not against whoever owns the file.
- **Misses are shown.** On the 40 requests the tool found 16 of 16 planted faults and held none of 24 right ones. In so small a test up to about 17 of 100 such faults could still slip through. The same bill with one date moved by a day is not caught. The worksheet found 6 of 16.

![The count of faults found, beside the worksheet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/builder-payment-bill-trace/docs/detail.png)

## Who runs it this way

- The United States bank supervisor's [handbook on commercial real estate lending](https://www.occ.treas.gov/publications-and-resources/publications/comptrollers-handbook/files/commercial-real-estate-lending/pub-ch-commercial-real-estate.pdf) names site inspections, lien searches before paying out, budget monitoring and two approvals as controls, and warns of paying subcontractors for work performed elsewhere. It calls paying bill by bill the voucher basis: occasional, more control, more work. It also says 10 to 20 percent is normally held back under a progress payment plan. It is written for banks; a private lender is not bound by it.
- A [federal housing program's handbook](https://www.hud.gov/sites/documents/42321s2c10hsgh.pdf) (section 10.8) advances construction money in line with the progress the inspector approved, asks for bills or receipts for other items, and keeps 10 percent back. Its rules are for that program only.
- The made-up waiver follows the shape of California's two forms for a progress payment, [conditional](https://california.public.law/codes/civil_code_section_8132) and [unconditional](https://california.public.law/codes/civil_code_section_8134) (read in a private copy of the law). The conditional one counts only once the money has arrived. This is not legal advice.
- Checking against what is really there at each step, stopping for a person and capping the number of rounds follow [this guide to building agents](https://www.anthropic.com/engineering/building-effective-agents). The reading schema follows [structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md); the quoted words are a schema field because [citations](https://platform.claude.com/docs/en/build-with-claude/citations.md) cannot be combined with it. The refused writes use [`set_authorizer`](https://docs.python.org/3.11/library/sqlite3.html).
- Looking a bill up by its work on the builder's other loans is our own method in this demo.

## Architecture

```mermaid
flowchart LR
  P[Papers] --> R[reader.py: recorded reading, quote check]
  R --> C[checks.py and duplicate.sql]
  C -->|reader connection| D[(SQLite, one file per visitor)]
  H[Person] -->|approver connection| D
  H --> S[release step] -->|release connection| D
  W[FastAPI and one page] --> C
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, pydantic, one static page |
| Data | SQLite, duplicate search in plain SQL |
| Reading | Recorded answers of Claude Sonnet 5.6 |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/builder-payment-bill-trace
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m paytrace
```

Open http://localhost:8080. The REST calls are at `/docs`.

## Technical details

- **Privacy:** no sign-in, no upload. A random cookie keeps each visitor's copy apart.
- **Limits:** one example request, one waiver per request, at most 20 versions, 200 visitor copies.
- **Data:** the 40 requests come from seed 20260710 in `gen.py`, which the checks never import. `tools/record.py` records the readings.
- **Tests:** each fault and odd case, each forbidden write, approval and release.
- **Assumption:** minutes by hand (45), with the tool (6) and per held request (15) are assumed, not measured. Time 20 real requests by hand first.
- **Left out:** a decision on the loan, a builder score, uploads, a bank link. None is needed to hold one line.
- **Main choice:** exact match on tradesperson, dates, total and work lines. A looser match would catch retyped bills and also hold weekly rentals.
- **Ten times the size:** index the paid bills and move from one file to a database server with roles.
- **Where data lives:** in temporary files on the server, removed at restart. Real borrower data would fall under the lender's privacy duties and needs access control and a retention rule.
- **Documents:** [workflow](docs/workflow.md), [runbook](docs/runbook.md).
