# Payout close desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payout-close-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![MariaDB](https://img.shields.io/badge/MariaDB-003545?logo=mariadb&logoColor=white)](https://mariadb.org/)

A shop sells on installments. A card processor collects the payments and sends the money to the
bank in batches, minus its fee. At month end someone has to show that the books, the processor
and the bank agree. This app matches the three, explains each difference in plain words, and
proposes the accounting entry that fixes it.

**Live demo: [payout-close-desk-demo.tanglement.dev](https://payout-close-desk-demo.tanglement.dev)**

All orders, payments and bank deposits are invented.

![The November close with the differences listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payout-close-desk/docs/main.webp)

## Try it

1. Open the live demo. Visitors share one set of data, so press **Reset data** first. The banner says 7 breaks stop November from closing, with $33.97 unexplained.
2. Press **Close month**, then **Close November**. It is refused: the checklist is not complete, with 7 open.
3. Press **Breaks**, then **Post adjustment** on the card titled **Wrong fee**. The button changes to **Posted** and the banner counts 6.
4. Press **Post adjustment** on the other cards. **Unexplained** reaches $0.00 and the banner says November is ready to close.
5. Press **Close month**, then **Close November**. The checklist shows three ticks and the audit trail lists what was posted. **Download reconciliation report (CSV)** saves the breaks, the charges still in transit and the trial balance.

## What it does

One page with four tabs.

| Part | What it shows |
|---|---|
| Breaks | One card per difference: the reason, the proposed journal entry and a button to post it |
| Payouts | Each bank batch with the reported and received amounts, and the recent charges still waiting for a payout |
| Journal | Up to 40 journal entries, with posted adjustments first |
| Close month | The checklist, the close button, the report, the trial balance and the audit trail |

A break is a difference the matching rules found. They cover a wrong fee, a wrong amount, a
charge made twice, a charge missing from the books, a charge never paid out, a refund not
booked and a short bank deposit.

## Why it is built this way

- **The close checks the clearing balance, not only the list of cards.** Charges go into a processor clearing account and bank deposits take them out. The close is refused while a card is open, debits and credits differ, or that balance differs from the charges still in transit. Limit: it covers one invented month.
- **One adjustment per break.** The journal entry has a unique key in the database, so a second post of the same break is refused. Limit: **Reset data** removes the adjustments, and the break can then be posted again.
- **A closed month takes no new adjustment.** Posting and closing both lock the month's row in the database before they act. Limit: **Reset data** opens the month again, and the data is shared.
- **The sample entries are tested.** A Go test checks that each proposed entry balances, and that together they leave the clearing account equal to the money in transit. Limit: it tests the sample month only.

![The month-end screen after the adjustments are posted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payout-close-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser, React] -->|JSON| S[Go HTTP server]
  S --> T[store package]
  T --> R[Matching rules in recon]
  T --> D[(MariaDB)]
  D --> T
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library HTTP server |
| Screen | React 18 and TypeScript, built with Vite |
| Data | MariaDB through the Go MySQL driver |
| Tests | Go tests for the matching rules, and for closing and repeat posts against a real database |

## Run it

Needs Go 1.22 or newer, Node 18, or 20 or newer, and Docker for the database. Run from this folder.

```bash
docker run -d --name books -e MARIADB_ROOT_PASSWORD=pw -e MARIADB_DATABASE=books -p 127.0.0.1:3306:3306 mariadb:11
export MYSQL_DSN='root:pw@tcp(127.0.0.1:3306)/books'
cd web
npm ci
npm run build
cd ..
# wait about 30 seconds here: the tests do not wait for the database
go test ./...
go run .   # http://localhost:8080
```

## Technical details

- **Matching:** plain rules in `recon/`, with amounts in whole cents. The contract fee is 2.9% plus 30 cents, rounded half up. No AI model is used.
- **Data:** the tables are emptied and the sample month is loaded again at each start and on **Reset data**.
- **API:** `GET /api/state`, `POST /api/breaks/{id}/post`, `POST /api/close`, `POST /api/reset`, `GET /api/reconciliation.csv`, `GET /health` and `GET /metrics` in Prometheus text format.
- **Container:** the Dockerfile builds one image that starts its own MariaDB when `MYSQL_DSN` is not set.
- **Tests:** without `MYSQL_DSN` the database tests are skipped.
- **Privacy:** there is no sign-in, and visitors share the data.
- **Not included:** other months, other currencies and importing real processor files.
