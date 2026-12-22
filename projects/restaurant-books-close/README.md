# restaurant-books-close

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://restaurant-books-close-demo.tanglement.dev

![month close screen with four open items](docs/screenshot.png)

A restaurant's month does not close when a card payout is late or short, when the bank sends the same charge twice, or when nobody knows what a purchase was. This demo brings sales, payouts, payroll and bank activity into one set of books, handles repeated records safely, and asks a person only about what it cannot prove. The restaurants and all figures are invented.

## Try it

1. Press **Start over**. The top card reads **4 things to settle** and lists a purchase with no category, a possible duplicate charge, a short payout and a late payout.
2. Press **Send every feed again**. The message reads **36 records received: 0 new ledger entries, 36 already seen, 0 changed**.
3. Press **Deliver the late bank deposit**. The late payout matches and moves to **Settled** without anyone touching it.
4. Press **Same charge, keep one** and **Book as chargeback**. In the **Category** list pick **Repairs and maintenance**, press **Approve category**, then **Close the month**. The message reads **November 2026 is closed**.
5. Open **For other teams**. Press **Post a gift card sale** (accepted, 201), **Reuse its reference with a new amount** (refused, 409) and **Post an unbalanced entry** (refused, 422). If another visitor posted the sale first, the first button answers 200 and posts nothing.

## Why it is built this way

- The database itself refuses entries that do not balance, edits, deletions and postings into a closed month. A new service writing to these tables cannot skip the rules.
- Every record is stored under its source and id with a fingerprint of its contents. A repeat posts nothing, and a repeat with different figures is flagged instead of overwriting the books.
- Matching runs over everything still unmatched, so it does not matter whether the payout notice or the bank deposit arrives first.
- A category is posted without a person only if its suggestions were at least 95% right on labelled bank lines the model was not trained on. Repairs fails that bar here, so a person decides.

## Technical details

- Kotlin 1.9 on JDK 21 with Ktor, PostgreSQL 16 through JDBC, React 18 and TypeScript built with Vite.
- Money is whole cents. Writers are serialised with a PostgreSQL advisory lock, which is simple and limits write throughput to one at a time.
- One container. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests run against a real PostgreSQL in CI: replays in shuffled and concurrent order, arrival order, the database refusals, month close, late records and the posting interface. Vitest covers the money and message formatting.
- The category model is a small word-count classifier, not a language model. The labelled lines are generated and far cleaner than real bank data, so the scores show how the gate works and nothing about real accuracy.
- Not included: real bank or processor connections, sign-in, more than one business, schema migrations, matching one deposit to several payouts.

```sh
docker build -t restaurant-books-close . && docker run -p 8080:8080 restaurant-books-close
```
