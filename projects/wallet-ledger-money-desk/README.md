# A wallet ledger where the balance cannot be edited

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wallet-ledger-money-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=000)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

When an app holds people's money, a balance that someone can overwrite will one day be wrong.
In this wallet the balance is the sum of its entries. The page lets you retry, race, undo and
damage payments and see what happens to the books.

**Live demo: [wallet-ledger-money-desk.demo.tanglement.ai](https://wallet-ledger-money-desk.demo.tanglement.ai)**

All accounts and money are invented.

![Three retries of one payment posted once](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-ledger-money-desk/docs/main.webp)

## Try it

1. Press **Reset demo**. The badge reads "Books: balanced".
2. Press **Send it 3 times, same key**. One transfer posts and the other two return it. Then press **Send 3 times, new key each time**: two more payments post before the money runs out.
3. Press **Race two withdrawals**. One withdraws the whole balance and the other is refused.
4. Press **Deposit 20.00 to ben**, then **Reverse** on that row twice. A row with opposite entries appears, and the second try is refused.
5. Press **Roll back to v1**, then **Migrate to v2**. Balances are unchanged. Then press **Hand-edit a bad row**: the badge says the books are broken.

## What it does

| Part | What it does |
|---|---|
| Retry | Sends one payment three times, with one key or three |
| Spend more than you have | Tries to overdraw an account and races two withdrawals |
| Undo | Posts a deposit or payment and reverses it from the history |
| Ship and roll back | Changes the schema version, adds a broken row and resets |
| Balances and history | Shows each balance and the 25 newest transfers |

## Why it is built this way

- **A balance is a sum of entries.** No balance column exists. Limit: the demo's own button can write a one-sided entry, which the check then reports.
- **A transfer and its entries are written in one database transaction.** A failure rolls the whole write back. Limit: the database is in memory, so a restart starts over.
- **A repeated key returns the transfer it first posted.** The same key with other accounts or amounts is then refused. Limit: a refused request does not use up its key, the memo is not compared, and a client that sends a new key each time is charged again.
- **A withdrawal that would leave a user below zero is refused.** The check runs in the same transaction as the write. Limit: one server process handles one write at a time, so the race here is not a test of a multi-server setup.
- **Undo adds rows.** A reversal posts opposite entries, and a second reversal under a new key is refused. Limit: it also fails if the receiver has already spent the money.

![The badge reporting broken books after a hand edit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-ledger-money-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> S[Node server] --> L[Ledger]
  L --> D[(SQLite: accounts, transfers, entries)]
  D --> R[Reconcile check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | JavaScript on Node.js, its built-in web server |
| Database | SQLite through the built-in `node:sqlite` module |
| Page | One HTML file with its script inside |
| Tests | Node's test runner |

## Run it

Needs Node 22.13 or later. There is nothing to install.

```bash
cd projects/wallet-ledger-money-desk
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Amounts** are whole cents, and the entries of one transfer must add to zero.
- **The check** looks for transfers that do not add to zero, users below zero, and house and user totals that do not mirror each other.
- **Privacy and safety:** there is no sign-in. Anyone can call the API, and a negative transfer amount moves money the other way.
- **State:** one ledger shared by all visitors. **Reset demo** resets it for everyone.
- **Schema:** version 2 adds one column and an index. Rolling back drops them, and any value in that column with them.
- **Code:** `src/ledger.js` holds the rules and `src/server.js` the API.
- **Tests:** they cover repeated keys, rollback, reversal, the check, schema changes and two withdrawals sent at once.
- **Not included:** users, currencies, fees and a payment processor. A real wallet would need a server database that locks rows.
