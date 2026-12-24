# Agreement Cutover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agreement-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232a?logo=react)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company moving its purchasing to Oracle Fusion Cloud often has the same supplier deal twice: once as a signed contract
and once as an agreement in the old system. Load both, and buyers can spend the money twice. This desk finds those pairs,
works out the right amount for each new agreement, and proves that the totals still match after a test load.

**Live demo: [agreement-cutover-desk-demo.tanglement.dev](https://agreement-cutover-desk-demo.tanglement.dev)**

All suppliers, contracts and amounts are invented.

![The deals, with the amount that would be spent twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agreement-cutover-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The top line says buyers could spend $5,254,500 that is not there, and why.
2. Open **Inbound freight**. The contract and the agreement use two supplier numbers with one tax number. Compare what each answer leaves to spend, then press **Same deal, one amount**.
3. Press **Accept all open proposals**. Open **2 Test load** and press **Run test load**. 19 documents load and 5 are rejected.
4. For unit "DR" choose `Drum` and press **Map unit**. For the cleaning supplier choose `DEPOT` and press **Change site**. Press **Run the load again**: 5 load, and the 19 already there are left alone.
5. Press **See the proof**. It reads **Go, with exceptions to sign off**. $1,939,000 is left to spend on both sides.

Then open **1 Decide**, choose **Lab instrument service** and press **Record amendment 1 as signed**. The deal is no longer
held back, and the test environment is emptied because its files changed.

## Screens

| Screen | What it does |
|---|---|
| 1 Decide | Every deal with its signed contract, old agreement, Fusion document and amount to load. Open questions show the facts and what each answer leaves to spend |
| 2 Test load | Runs the load files through import checks, lists rejections and lets you correct them |
| 3 Proof | Go or no-go, exceptions to sign off, and old records against loaded documents, deal by deal |
| Extracts | The nine input files. Edit, paste or upload your own |

## Why it is built this way

- **One document holds the money.** Each buying deal gets a blanket or contract purchase agreement. The contract record loads with an amount of zero and a link to it.
- **Open orders are added back.** An order that moves draws on the new agreement again. So the limit is what is left to spend plus the open orders. Switch **Open orders at cutover** to *Finish in the old system* and the limits drop by exactly that part.
- **A guess never becomes a decision.** A match by tax number, dates, amounts and items is only a proposal. The gate stays at no-go while a question is open. **Download decision log** shows which answers were given one by one and which were accepted together.
- **Only signed amendments count.** If more was ordered than was signed, the proposal is to hold the deal back until the amendment is signed.
- **The proof does not trust the load files.** It works out the expected figures from the old records again. A test changes one limit in a file and checks that the proof reports the difference.

![The proof after the second load](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agreement-cutover-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[FastAPI: built files and /health] --> B
  subgraph B[Browser]
    E[Nine CSV extracts] --> P[Checks and deal plan]
    D[Decisions] --> P
    P --> F[Load files]
    F --> I[Import checks] --> T[(Test environment)]
    T --> R[Proof]
    E --> R
    D --> R
  end
```

## Stack

| Layer | Choice |
|---|---|
| Rules and screen | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t agreement-cutover-desk .
docker run -p 8080:8080 agreement-cutover-desk
```

For the tests: `npm ci && npm test` in `web/`, and `pip install -e ".[dev]" && pytest` here.

## Technical details

- **Privacy:** files are read in the browser and kept in its local storage. The page's security policy forbids it to send data anywhere. **Reset sample data** removes them. Visitors never see each other's work.
- **Load files:** named after the interface tables `PO_HEADERS_INTERFACE`, `PO_LINES_INTERFACE` and `OKC_IMP_CONTRACT_HEADERS`, with only the columns this load fills. They are not the finished import templates. Check them against your release.
- **Import checks:** played by this app, with no connection to Fusion. They cover supplier sites, units, agreement lines, agreement limits, missing agreements and documents that already exist. A real environment checks more.
- **Money:** kept in whole cents. When agreements share one signed amount, it is split by the room each has left, with no cent lost.
- **Tests:** figures worked out by hand, broken input files, and 40 random sets of deals that must tie after a clean load.
- **Limits:** one currency per load, 2 MB per file, and one agreement per order. A contract bought through a single order without an agreement is not matched to that order.
- **Not included:** clause text, approvals, attachments, sign-in and project billing. Contract terms are only marked as standard or as "signed document attached".
