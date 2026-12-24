# Paid Request Recovery Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paid-request-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A client pays for a translation or an interpreter, and nobody is booked. The request got lost between
the web form, the CRM, the payment and the project system. This desk finds those requests, shows what
they share, and repairs them without booking the same job twice.

**Live demo: [paid-request-recovery-desk-demo.tanglement.dev](https://paid-request-recovery-desk-demo.tanglement.dev)**

All clients, requests and amounts are invented.

![Broken requests, the most urgent first, with the records of one request beside them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paid-request-recovery-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says 9 client requests are paid and have no project. **What the lost requests share** names form version 4.12 together with a region or script code in the target language, and two unpaid quotes that will probably be lost next.
2. In the list, press **Dunmore School District**. Someone already typed its project in by hand, so the repair links that project and makes no second one.
3. Press **Run the safe repairs**. The project system goes silent on the second new project and the run stops: the project may or may not exist.
4. Press **Look it up and continue**. The desk asks by deal number, finds the project, sends nothing again and finishes the rest. **What was done** lists each step.
5. Six requests still wait for a person. Open **Marlow Pharma** and press **Refund** for the second payment, PAY-8890. Or open **Data and rules**, add `zh-Hant=ZH-TW` to the language map and press **Apply rules**: one held request becomes safe to repair.

## Screens

| Screen | What it does |
|---|---|
| Broken requests | The queue, the shared cause, the records behind each break, the repair and its log |
| Client access | Runs the portal's project query as each client and names projects that open for the wrong one |
| Team notes | One note each for Engineering, Operations, Finance and Sales, ready to copy |
| Data and rules | The seven exports as CSV to edit, paste or open, the time limits and the language map |

## Why it is built this way

- **A lost answer is an open question.** The desk stops, then looks for the deal number in the project system before it sends the call again. Both cases can be tried: silent after the save, and silent before it. The project system here is a stand-in inside the app.
- **Only repairs the records can prove run on their own.** Two possible projects, an unmapped language, a part payment, two CRM deals for one request or a date gone by wait for a named team. The rules see only what the exports hold.
- **The cause needs a pair of fields.** Each field, then each pair, is scored by how well it separates lost requests from good ones. Below 3 lost requests, or without a clear pattern, the desk says so. It is a pattern, not proof.
- **Access is tested from the client's side.** The portal query can be correct and still show the wrong papers when the project was filed under the wrong client. Projects tied to no request cannot be judged and are listed.

![The run stopped on a call without an answer, then found the project](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paid-request-recovery-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: Next.js page keeps the tables] -->|tables, rules, log| A[FastAPI]
  A --> S[(SQLite in memory, one per call)]
  S --> C[Checks and shared cause]
  C --> R[Safe repairs]
  R --> P[Stand-in project system]
  P --> S
  A -->|new tables, report| B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, Next.js 16 as a static export, React 19 |
| API | Python, FastAPI, Pydantic |
| Data | SQLite in memory for the joins |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t paid-request-recovery-desk .
docker run -p 8080:8080 paid-request-recovery-desk
```

Then open http://localhost:8080. The tests need Python 3.11 and Node 22:

```bash
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the server keeps no rows. Each call brings the tables, and the result goes back to the page, which stores it in that browser. Visitors do not share data, and a restart loses nothing.
- **Limits:** 3000 rows per export and 6 MB per call. Over 100 loose projects for one client and service go to a person. Times are taken as one time zone and amounts as US dollars.
- **Exports:** accounts, requests, deals, payments, projects, invoices and mails. A bad row is refused with its line and column.
- **Payments without a request:** money on a deal that is missing, or whose request is missing, is listed under the queue.
- **Order:** a project in the wrong client's account first, then jobs nobody can deliver by date needed, then money, mail and requests missing from the CRM.
- **Tests:** the rules, both kinds of lost answer, the shared cause and the refusals, on small cases worked out by hand.
- **Not included:** live connections to a CRM, project or payment system, sign-in, staff roles, and real refunds or mails.
