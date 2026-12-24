# MSP SLA and Invoice Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://msp-sla-invoice-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company pays an outside IT provider to run its help desk. Each month the provider sends a report that says
nearly every ticket was on time, and an invoice. This app runs the contract's own clock over the ticket history,
checks each billed line, and says what to pay, what to dispute and what to do about the contract.

**Live demo: [msp-sla-invoice-review-demo.tanglement.dev](https://msp-sla-invoice-review-demo.tanglement.dev)**

The provider, tickets, people, devices and prices are invented.

![The reported service level beside the one the contract gives, with the payment advice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-sla-invoice-review/docs/screenshot.png)

## Try it

1. Read the top of the page. The provider reports 97.8% of tickets resolved in time. By the contract's clock it is 89.5%, so the advice is to pay $16,086.30 of $19,523.00.
2. Press **Open your weakest case**. It is ticket 4230. The provider stopped its clock for 4 h 30 min to wait for a user nobody had asked. In **What the provider sent** type `Call record` and press **Accept the evidence**. The ticket is now met, the service level is 90.2%, and the credit falls from $1,640.70 to $820.35. Press **Withdraw** to take it back.
3. Open **Invoice**. 16 of 294 lines do not match, such as people who left, shared mailboxes, retired devices and a raised fee.
4. Open **Contract** and set **Review date** to 17 December 2026. The dispute period is over, so the advice is to pay in full and claim $3,436.70 on the next invoice.
5. Open **Letter**. It lists each disputed ticket and line with its times and rule. **Copy letter** or **Download** it.

## What it does

| Part | What it does |
|---|---|
| Top of the page | Reported and recalculated service level on the credit scale, and the three decisions |
| Tickets | Every ticket where report and contract disagree, and why |
| Invoice | Billed lines that are not owed, and people or devices missing from the invoice |
| Contract | Missed months, the notice date, and terms you can change |
| Letter | The dispute, ready to send |
| Your files | Edit, paste or upload your own five CSV exports and the contract terms |

## Why it is built this way

- **A pause has to be earned.** The check is only as good as the ticket history you export. Waiting on user stops the clock only while a question to that user is unanswered. Waiting on vendor needs a case number. Any other open status keeps the clock running.
- **Common ways to lose a miss are checked.** A lowered priority needs an approval, a reopened ticket carries its clock on, an automatic reply is not a response, and an open ticket counts once its target runs out. A trick outside this list is not detected.
- **It corrects mistakes in both directions.** A miss reported by mistake is corrected in the provider's favour, and evidence you accept leaves the letter. The recalculated level is rounded down on screen, but the credit uses the exact fraction.
- **It shows where your case is thin.** It counts the tickets the provider must win back to cut your credit, and opens the ticket that one point can turn and that is least over its target. It cannot judge the evidence itself.
- **Dates change the advice.** You enter the dates. Money is held back only inside the dispute period. In the sample, notice sent by 31 December stops the renewal. After that, three missed months in six are the only way out before the renewal without an exit fee.

![One ticket on the provider's clock and on the contract's clock](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-sla-invoice-review/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds files and decisions] -->|POST /api/review| A[FastAPI, keeps nothing]
  A --> F[files.py: reads the CSV rows]
  F --> T[tickets.py: runs the clock]
  A --> I[invoice.py: checks the lines]
  T --> D[decide.py: credit, payment, contract]
  I --> D
  D --> L[letter.py]
  L --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Page | React 19, TypeScript, Vite |
| Data | CSV and JSON files, no database |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```bash
docker build -t msp-sla-invoice-review .
docker run -p 8080:8080 msp-sla-invoice-review
# then open http://localhost:8080
```

## Technical details

- **Privacy:** each review is one request. The server stores no file and no decision. Your work stays in the browser tab, so visitors do not share data and a server restart loses nothing.
- **Time:** support hours, holidays and the time zone come from the contract.
- **Wrong input:** a row that cannot be read is named by file and line, and the last good result stays on the page. Files may total 4 MB, with up to 3,000 tickets.
- **Tests:** the clock and money cases were worked out by hand. 400 random ticket histories also check that the drawn strip adds up to the clock.
- **Sample:** `tools/make_sample.py` writes it from a fixed seed. The 17 disputed tickets are written by hand.
- **Not included:** a live link to a ticket system, Jamf, Intune or Entra ID, sign-in, and legal advice. Exports need the column names shown under **Your files**.
