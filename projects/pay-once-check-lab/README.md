# Pay-Once Check Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pay-once-check-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-20232a?logo=react)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A digital check can be deposited on screen, printed on paper, or voided by the payer. If two of these
happen at once, a payment company can pay the same check twice. This app attacks one check in five
ways, on two versions of the code, and shows how a design that claims the check first pays it once.

**Live demo: [pay-once-check-lab-demo.tanglement.dev](https://pay-once-check-lab-demo.tanglement.dev)**

All people, companies, checks and the bank are invented. No money moves.

![Read-then-pay code paid one check many times, the claim-first design paid it once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-once-check-lab/docs/screenshot.png)

## Try it

1. Open the page. One attack has already run: 20 presses on the two deposit buttons at once. The left side shows what read-then-pay code paid out, the right side what this design paid.
2. Choose **The server dies halfway** and press **Run the attack**. The bank has paid, but the server stopped before it wrote that down. Read-then-pay code pays again. This design asks the bank first.
3. Open **Be the recipient**. Under **What the bank does with a deposit** choose `Pays, but the answer is lost`, then press **Instant deposit**. Bank and books now differ.
4. Press **Bank transfer**. It is refused, because the check may already be paid.
5. Press **Ask the bank now**. The books are written and the check is marked `PAID`. If you wait about a minute, the recovery job does this for you.

## Screens

| Screen | What it does |
|---|---|
| Attack a check | Runs one of five attacks on two versions of the code and compares money, books and messages |
| Be the recipient | One check by hand: deposit, print, cash, cancel, void, return, and a bank that misbehaves on request |

## Why it is built this way

- **One index decides, not the code.** A deposit, a paper copy and a void are rows in one table, `claims`. A partial unique index allows one live row per check, so the database picks the winner. It covers this database only. It cannot see a payment made outside it.
- **No answer is not a failure.** A payment without an answer becomes `unknown` and still holds the check. The recovery job asks the bank by reference, or sends the same reference again. This relies on the bank giving one answer per reference.
- **The claim is saved before the bank is called.** After a crash the open claim is still there to be finished. Books are written in the same transaction that ends the claim. The lab tests this with an exception after the bank call, not with a killed process.
- **Both versions face the same attack.** They run the same script on the same PostgreSQL. Read-then-pay code reads a status, calls the bank without a reference and writes the status. If it sent the check's own id as the reference, it would pass three of the five attacks. The void and the paper copy would still go wrong.

![A lost bank answer: the check stays held and a second way to pay is refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pay-once-check-lab/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React app] --> A[FastAPI]
  A --> C[Claims: claim, send, settle]
  A --> L[Attack scripts]
  L --> C
  L --> U[Read-then-pay code]
  J[Recovery job] --> C
  C --> P[(PostgreSQL: claims and entries)]
  C --> K[Simulated bank]
  U --> K
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, `psycopg` with a connection pool and plain SQL |
| Database | PostgreSQL with a partial unique index and double entries |
| Front end | React 19, TypeScript, Vite |
| Tests | pytest against a real PostgreSQL, Vitest for amounts and headlines |

## Run it

Needs Docker. The image carries its own PostgreSQL.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/pay-once-check-lab
docker build -t pay-once-check-lab .
docker run -p 8080:8080 pay-once-check-lab
```

Then open port 8080. For the tests, set `DATABASE_URL` to a PostgreSQL database they may write to, then run `pip install -e ".[dev]"` and `pytest -q`.

## Technical details

- **API:** writing a check needs an `Idempotency-Key` header. The same key and contents give the same check, other contents are refused.
- **Bank returns:** a paid bank transfer can come back. The books are reversed and the check is free again.
- **Privacy:** a check is found by a random link. The page asks for no bank details. Rows are deleted after about two hours, by **Reset sample data** (your own checks), or when the demo sleeps.
- **Limits:** the 40 presses at most come from threads in one server process, and attacks run one at a time.
- **Tests:** 20 deposits at once, void against deposit, cancel against cash, and many recoveries at once, each checked in the bank and in the books.
- **Not included:** sign-in, a real bank connection, fraud checks, check images, a crash in the middle of a bank return, and a paper copy whose approval is lost on the way to the other bank.
