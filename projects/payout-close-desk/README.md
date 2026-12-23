# Payout close desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![Go 1.24](https://img.shields.io/badge/go-1.24-00ADD8)
![React 18](https://img.shields.io/badge/react-18-61DAFB)
![MySQL protocol](https://img.shields.io/badge/db-MySQL%20%2F%20MariaDB-4479A1)

**Live:** https://payout-close-desk-demo.tanglement.dev

![The November close with seven breaks to resolve](docs/screenshot.png)

A shop sells on installments. A card processor collects each payment and sends the money to the bank in weekly batches, minus its fee. At month end the accountant has to prove that the books, the processor and the bank agree. This demo matches the three, explains every difference in one sentence, proposes the journal entry that fixes it, and will not close the month until nothing is left unexplained. All data is invented.

## Try it

1. Open the page. The banner says **7 breaks stop November from closing** and shows **Unexplained $33.97**. Visitors share the data, so press **Reset data** first if it shows something else.
2. Press **Close month**, then **Close November**. It is refused: "the checklist is not complete ... (7 open)".
3. Press **Breaks**, then **Post adjustment** on the **Wrong fee** card. The card turns green, reads **Posted**, and the banner counts 6.
4. Press **Post adjustment** on the other six cards. **Unexplained** reaches **$0.00** and the banner says November is ready to close.
5. Press **Close month**, then **Close November**. All three checks are ticked, the audit trail lists what was posted, and **Download reconciliation report (CSV)** gives the file an auditor would ask for. **Reset data** starts over.

The first load after a quiet spell can take a minute.

## Why it is built this way

- **One account has to empty.** Charges go into a processor clearing account and bank deposits take them out. What is left must equal the charges not yet paid out. Anything else is a break, so nothing can hide in a total.
- **Every break carries its own entry.** A test checks that each proposed entry balances and that posting all of them leaves exactly the in-transit amount.
- **Posting twice is impossible.** Each adjustment has a unique key in the database, so a double click or a retried request books it once.
- **Closing is a lock, not a label.** Posting and closing both lock the period row, so no entry can slip in while the month is being closed.

## Technical details

- Go standard library HTTP server with a JSON API: `GET /api/state`, `POST /api/breaks/{id}/post`, `POST /api/close`, `GET /api/reconciliation.csv`, `GET /health`, `GET /metrics` (Prometheus text format).
- The matching rules are plain functions in `recon/`, with amounts in integer cents. `store/` keeps the books in MySQL-protocol SQL. The demo container runs MariaDB; Amazon Aurora has not been tried.
- React 18 and TypeScript, built with Vite.
- Data is rebuilt on every start, and visitors share it.
- Tests: Go unit tests for the matching rules, and tests against a real MariaDB for closing, the period lock and six simultaneous posts. CI runs both and type-checks the front end.
- Not included: sign-in, more than one month, currencies other than US dollars, importing real processor files.

```sh
docker build -t payout-close-desk . && docker run -p 8080:8080 payout-close-desk
```
