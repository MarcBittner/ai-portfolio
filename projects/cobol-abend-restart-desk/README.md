# COBOL Abend Restart Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cobol-abend-restart-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![COBOL](https://img.shields.io/badge/COBOL-GnuCOBOL_3.2-005CA5)](https://gnucobol.sourceforge.io/)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A nightly COBOL job stops halfway through a payment file. Finding the bad record is the easy part.
A wrong restart then posts payments to the loans twice, and the job reports nothing unusual. This desk finds the
cause, runs a restart on a copy, and shows which accounts would come out wrong.

**Live demo: [cobol-abend-restart-desk-demo.tanglement.dev](https://cobol-abend-restart-desk-demo.tanglement.dev)**

The job, the accounts and the payments are invented.

![The bad packed field on the left, and a restart that posts two payments twice on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cobol-abend-restart-desk/docs/screenshot.png)

## Try it

1. Read **Why it stopped**: record 13 has spaces where a packed amount belongs. Press **Run this restart on a copy**. The released program stops at the same record again.
2. Choose **Changed: a bad amount goes to suspense** and **After the last checkpoint**, then run it. The job ends normally, yet account 100148 is 500.00 short: payments 11 and 12 were posted twice.
3. Choose **Back out the updates after the checkpoint** and run it. The account balances are right.
4. Press **Compare both programs**, then **Write the change record** for the restart you chose.
5. Change a payment in **Run the job on your own payments** and run the job on it. **Reset sample data** starts again.

## What it does

| Part | What it does |
|---|---|
| Why it stopped | Shows the record as fields, the bad bytes, the COBOL statement and the last checkpoint |
| Try a restart | Runs one of 12 combinations of program, start and account file, and lists the wrong accounts |
| Prove the program change | Runs both programs on good payments and compares the files they write |
| Change record | Cause, change, steps, evidence, what is left to do and the way back |
| Your own payments | Runs the same job on a list you type, with your checkpoint interval |
| Read your own record | Decodes bytes with a copybook you paste, in ASCII or EBCDIC |

## Why it is built this way

- **The COBOL is real.** The job and the restarts are runs of compiled GnuCOBOL programs on files. The stop, the checkpoints and the reports come from those runs. The record reader, the balance check and the file comparison are Python.
- **The job's own report is not taken as proof.** The changed program returns code 4 with the same message for a safe restart and for one that posts payments twice. The desk works out each balance separately, as the opening balance less each good payment once.
- **The suspense amount stays open.** The trailer total suggests that the blank amount was 80.00. The desk says so and leaves the payment in suspense, because only the sender can confirm it.
- **A change record needs a safe restart.** The desk refuses to write one when an account would be wrong, when a payment is posted twice or missed, or when the two programs differ on good payments.

![A safe restart, the comparison of both programs and the change record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cobol-abend-restart-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> F[FastAPI]
  F --> W[Files in a folder for this request]
  W --> P[PAYPOST: released or changed]
  W --> K[BACKOUT]
  P --> A[(Accounts, journal, checkpoints, suspense)]
  K --> A
  A --> C[Balance check in Python]
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Batch programs | COBOL, GnuCOBOL 3.2 in IBM mode, indexed account file, copybooks |
| Server | Python 3.11, FastAPI |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | pytest, run against the compiled programs |

## Run it

Needs Docker.

```bash
docker build --target test -t restart-desk-test . && docker run --rm restart-desk-test
docker build -t restart-desk .
docker run --rm -p 8080:8080 restart-desk
```

## Technical details

- **Checkpoints:** PAYPOST writes its record count and totals after a chosen number of payments. Before each account update it writes the old balance to a journal, and BACKOUT puts those balances back.
- **The program change:** the changed PAYPOST tests `PAY-AMOUNT NUMERIC`. A payment that fails goes to a suspense file with its original bytes. The page shows the full source difference. The sample accounts and payments are small: PAYPOST has no `ON SIZE ERROR`, so the desk refuses payments too large for the balance field.
- **Copybook reader:** handles groups, `OCCURS`, `REDEFINES`, `COMP`, `COMP-3`, zoned signs and implied decimals. It names what it cannot read, such as `OCCURS` with a varying count.
- **Visitors:** the server keeps no state. Each request gets a temporary folder that is deleted when the answer is sent.
- **Limits:** this copy runs on Linux, so a blank is X'20'. On z/OS it is X'40' and the step ends with abend S0C7. There is no JCL, VSAM, CICS or DB2 here: the account file is GnuCOBOL's own indexed format. A real restart must also check that no other job has changed the accounts since. The NUMERIC test refuses the sign half bytes A, B and E, which z/OS arithmetic accepts.
